import re
import calendar
from datetime import date, datetime

import pandas as pd
import plotly.express as px
import streamlit as st

from db import (
    add_cat, del_tx, get_data, get_engine, get_months, get_backup,
    init_db, restore_backup, add_transactions, save_tx, update_tx,
)
from data import backup_csv, clean_backup, clean_csv, csv_mau


st.set_page_config(page_title="Quản lý chi tiêu", layout="wide")
try:
    db = get_engine()
    init_db(db)

except Exception as e:
    st.error(f"Không khởi tạo được ứng dụng: {e}")
    st.stop()


st.title("Quản lý chi tiêu cá nhân")
st.caption("Ghi nhận, phân loại và theo dõi thu chi của bạn")


def fmt(n):
    return f"{n:,.0f} ₫"


def parse_money(s):
    digits = re.sub(r"\D", "", str(s or ""))
    return int(digits) if digits else 0


def money_words(n):
    parts = []
    for unit, name in ((1_000_000_000, "tỷ"), (1_000_000, "triệu"), (1_000, "nghìn")):
        if n >= unit:
            parts.append(f"{n // unit} {name}")
            n %= unit
    if n:
        parts.append(f"{n} đồng")
    return " ".join(parts) if parts else "0 đồng"


def _reformat_money(key):
    v = parse_money(st.session_state.get(key, ""))
    st.session_state[key] = f"{v:,}" if v else ""


def money_input(label, key, default=0, container=st):
    if key not in st.session_state:
        st.session_state[key] = f"{default:,}" if default else ""
    container.text_input(label, key=key, on_change=_reformat_money, args=(key,),
                         placeholder="VD: 1,500,000")
    value = parse_money(st.session_state[key])
    if value:
        container.caption(f"= {fmt(value)} ({money_words(value)})")
    return value


def in_month(data, month, typ=None):
    rows = data[data["date"].astype(str).str[:7] == month]
    return rows[rows["type"] == typ] if typ else rows


def month_progress(month, today):
    year, month_number = (int(part) for part in month.split("-"))
    days = calendar.monthrange(year, month_number)[1]
    if (year, month_number) < (today.year, today.month):
        elapsed = days
    elif (year, month_number) == (today.year, today.month):
        elapsed = today.day
    else:
        elapsed = 0
    return elapsed, days


def parse_chat_amount(raw, unit):
    raw = raw.strip()
    if re.fullmatch(r"\d{1,3}(?:[.,]\d{3})+", raw):
        number = float(re.sub(r"[.,]", "", raw))
    else:
        number = float(raw.replace(",", "."))
    unit = (unit or "").lower()
    multiplier = 1_000_000 if unit in ("tr", "triệu") else 1_000 if unit in ("k", "nghìn", "ngàn", "ngan") else 1
    return round(number * multiplier)


def infer_chat_type(label):
    text = label.lower()
    incoming = ("lương", "nhận", "được trả", "thu được", "bán được", "bán hàng", "hoàn tiền", "refund", "thưởng", "lãi", "cổ tức", "cho thuê", "thu nhập")
    outgoing = ("mua", "ăn", "uống", "đổ", "trả", "thanh toán", "đóng", "nạp", "chi", "tiền thuê", "vé", "xăng", "cước", "phí")
    is_incoming = any(word in text for word in incoming) or bool(re.search(r"\bthu\b", text))
    is_outgoing = any(word in text for word in outgoing)
    return "Thu" if is_incoming and not is_outgoing else "Chi"


def infer_chat_category(label, typ):
    text = label.lower()
    if typ == "Thu":
        return next((cat for key, cat in (("lương", "Lương"), ("thưởng", "Thưởng"), ("đầu tư", "Đầu tư"), ("lãi", "Đầu tư")) if key in text), "Thu nhập khác")
    hints = [("ăn", "Ăn uống"), ("uống", "Ăn uống"), ("cà phê", "Ăn uống"), ("xăng", "Di chuyển"), ("xe", "Di chuyển"), ("vé", "Di chuyển"), ("sách", "Mua sắm"), ("mua", "Mua sắm"), ("thuê", "Nhà ở"), ("điện", "Hóa đơn"), ("nước", "Hóa đơn"), ("hóa đơn", "Hóa đơn"), ("thuốc", "Y tế"), ("khám", "Y tế"), ("phim", "Giải trí")]
    return next((cat for key, cat in hints if key in text), "Khác")


df = get_data(db)
months = get_months(db)
today = date.today()
month_now = today.strftime("%Y-%m")
month = st.selectbox("Tháng xem", months or [month_now], index=0)
tab1, tab2, tab3, tab4, tab5 = st.tabs(["Tổng quan", "Giao dịch", "Nhập nhanh & sự kiện", "Dữ liệu", "Cố vấn tài chính"])


with tab1:
    st.subheader(f"Tổng quan tháng {month}")
    dm = in_month(df, month)
    income = dm.loc[dm["type"] == "Thu", "amount"].sum()
    expense = dm.loc[dm["type"] == "Chi", "amount"].sum()
    balance = income - expense
    a, b, c = st.columns(3)
    a.metric("Tổng thu", fmt(income))
    b.metric("Tổng chi", fmt(expense))
    c.metric("Số dư ngân sách", fmt(balance))

    st.subheader("Dự báo cuối tháng")
    elapsed, days = month_progress(month, today)
    projected = expense / elapsed * days if elapsed else 0
    cols = st.columns(3)
    cols[0].metric("Chi trung bình/ngày", fmt(expense / elapsed if elapsed else 0))
    cols[1].metric("Dự báo chi tháng", fmt(projected))
    cols[2].metric("Số dư dự báo", fmt(income - projected), delta="Có nguy cơ thâm hụt" if projected > income else "Trong khả năng hiện tại", delta_color="inverse" if projected > income else "normal")
    with st.expander("Quy đổi chi tiêu thành giờ làm"):
        hourly_income = st.number_input("Thu nhập mỗi giờ (₫)", min_value=0, step=10000, key="hourly_income")
        if hourly_income:
            st.write(f"Chi tiêu tháng tương đương **{expense / hourly_income:.1f} giờ làm việc**.")

    st.subheader("Ngân sách theo danh mục")
    budget_cats = get_data(db, "category", "Chi")
    if budget_cats:
        with st.form("budget_form"):
            bc = st.selectbox("Danh mục ngân sách", budget_cats)
            ba = st.number_input("Hạn mức tháng (₫)", min_value=0, step=100000)
            if st.form_submit_button("Lưu hạn mức") and ba > 0:
                with db:
                    db.execute("INSERT INTO budget(month,category,amount) VALUES(?,?,?) ON CONFLICT(month,category) DO UPDATE SET amount=excluded.amount", (month, bc, ba))
                st.rerun()
        budgets = pd.read_sql("SELECT category,amount FROM budget WHERE month=? ORDER BY category", db, params=(month,))
        for _, budget in budgets.iterrows():
            spent_cat = dm.loc[(dm["type"] == "Chi") & (dm["category"] == budget["category"]), "amount"].sum()
            ratio = spent_cat / budget["amount"]
            st.write(f"**{budget['category']}** · {fmt(spent_cat)} / {fmt(budget['amount'])}")
            st.progress(min(float(ratio), 1.0))
            if ratio >= 1:
                st.error(f"Đã vượt 100% ngân sách {budget['category']}.")
            elif ratio >= .8:
                st.warning(f"Đã dùng {ratio:.0%} ngân sách {budget['category']}.")

    if dm.empty:
        st.info("Chưa có giao dịch trong tháng. Thêm giao dịch hoặc nhập CSV ở tab Giao dịch/Dữ liệu!")
    else:
        left, right = st.columns(2)
        by_cat = (
            dm[dm["type"] == "Chi"]
            .groupby("category", as_index=False)["amount"]
            .sum()
            .sort_values("amount", ascending=False)
        )
        if not by_cat.empty:
            fig_pie = px.pie(
                by_cat, names="category", values="amount", hole=0.45,
                title="Cơ cấu chi tiêu theo danh mục",
                color_discrete_sequence=px.colors.qualitative.Set2,
            )
            fig_pie.update_traces(
                textposition="inside", textinfo="percent",
                hovertemplate="%{label}<br>Số tiền: %{value:,.0f} ₫ (%{percent})<extra></extra>",
            )
            fig_pie.update_layout(margin=dict(t=50, b=20, l=20, r=20), legend_title_text="Danh mục")
            left.plotly_chart(fig_pie, width="stretch")
        else:
            left.info("Chưa có khoản chi trong tháng này.")

        daily = (
            dm.dropna(subset=["date"])
            .groupby(["date", "type"], as_index=False)["amount"]
            .sum()
            .sort_values("date")
        )
        if not daily.empty:
            daily["ngay"] = daily["date"].dt.strftime("%d/%m")
            day_order = daily["ngay"].drop_duplicates().tolist()
            fig_daily = px.bar(
                daily, x="ngay", y="amount", color="type", barmode="group",
                title="Thu chi theo ngày",
                labels={"ngay": "Ngày", "amount": "Số tiền (₫)", "type": "Loại"},
                color_discrete_map={"Thu": "#287C6E", "Chi": "#E05A47"},
                category_orders={"ngay": day_order, "type": ["Thu", "Chi"]},
            )
            fig_daily.update_traces(
                hovertemplate="%{fullData.name}<br>Ngày %{x}: %{y:,.0f} ₫<extra></extra>"
            )
            fig_daily.update_layout(
                xaxis_type="category", yaxis_tickformat=",.0f",
                margin=dict(t=50, b=20, l=20, r=20), legend_title_text="",
            )
            right.plotly_chart(fig_daily, width="stretch")

    valid_df = df.dropna(subset=["date"]).copy()
    if not valid_df.empty:
        valid_df["month"] = valid_df["date"].dt.strftime("%Y-%m")
        months_12 = sorted(valid_df["month"].unique())[-12:]
        trend = (
            valid_df[valid_df["type"] == "Chi"]
            .groupby("month")["amount"]
            .sum()
            .reindex(months_12, fill_value=0)
            .reset_index()
        )
        if trend["amount"].sum() > 0:
            fig_trend = px.bar(
                trend, x="month", y="amount",
                title="Xu hướng chi tiêu 12 tháng gần nhất",
                labels={"month": "Tháng", "amount": "Chi tiêu (₫)"},
                color_discrete_sequence=["#287C6E"],
            )
            fig_trend.update_traces(
                texttemplate="%{y:,.0f} ₫", textposition="outside", cliponaxis=False,
                hovertemplate="Tháng %{x}<br>Chi tiêu: %{y:,.0f} ₫<extra></extra>",
            )
            fig_trend.update_layout(
                xaxis_type="category", yaxis_tickformat=",.0f", bargap=0.4,
                uniformtext_minsize=9, uniformtext_mode="hide",
                margin=dict(t=60, b=20, l=20, r=20),
            )
            st.plotly_chart(fig_trend, width="stretch")
        
        if income > 0 or expense > 0:
            st.subheader("Tiến độ ngân sách")
            ratio = min(expense / income, 1.0) if income else 1.0
            st.write(f"Đã chi: {fmt(expense)} / {fmt(income)}")
            st.progress(ratio)

with tab5:
    st.subheader(f"Cố vấn tài chính · {month}")
    st.caption("Phân tích tự động dựa trên giao dịch và hạn mức bạn đã nhập.")
    if dm.empty:
        st.info("Chưa có giao dịch trong tháng này. Hãy thêm thu chi để nhận gợi ý phù hợp.")
    else:
        advice = []
        if income <= 0 and expense > 0:
            advice.append(("warning", "Chưa ghi nhận khoản thu trong tháng. Kiểm tra xem bạn đã nhập đủ lương hoặc nguồn thu khác chưa; số dư hiện tại có thể chưa phản ánh đầy đủ."))
        elif expense > income:
            advice.append(("error", f"Chi tiêu đang cao hơn thu nhập **{fmt(expense - income)}**. Tạm hoãn khoản mua sắm không thiết yếu và kiểm tra các giao dịch lớn trong tháng."))
        elif income > 0:
            save_rate = (income - expense) / income
            if save_rate < .1:
                advice.append(("warning", f"Bạn còn giữ lại khoảng **{save_rate:.0%}** thu nhập. Thử đặt hạn mức cho danh mục chi lớn nhất và chuyển một khoản tiết kiệm ngay khi nhận thu nhập."))
            elif save_rate >= .2:
                advice.append(("success", f"Bạn đang giữ lại **{save_rate:.0%}** thu nhập trong tháng. Có thể chuyển phần dư vào quỹ tiết kiệm hoặc mục tiêu đã đặt."))
            else:
                advice.append(("info", f"Bạn đang giữ lại **{save_rate:.0%}** thu nhập. Theo dõi các khoản chi linh hoạt để tăng phần dư nếu đó là mục tiêu của bạn."))

        expenses = dm[dm["type"] == "Chi"]
        if not expenses.empty and expense > 0:
            cat_totals = expenses.groupby("category")["amount"].sum().sort_values(ascending=False)
            top_cat, top_amount = cat_totals.index[0], cat_totals.iloc[0]
            share = top_amount / expense
            if share >= .35:
                advice.append(("info", f"**{top_cat}** là khoản chi lớn nhất, chiếm **{share:.0%}** tổng chi ({fmt(top_amount)}). Đây là danh mục nên xem lại đầu tiên nếu muốn giảm chi."))

        if month == month_now and today.day > 1:
            elapsed, days = month_progress(month, today)
            projected_expense = expense / elapsed * days
            if projected_expense > income and income > 0:
                advice.append(("error", f"Theo nhịp hiện tại, chi tiêu cuối tháng có thể đạt **{fmt(projected_expense)}**, cao hơn thu nhập. Hạn chế chi tùy ý trong những ngày còn lại."))

        budget_rows = pd.read_sql("SELECT category,amount FROM budget WHERE month=?", db, params=(month,))
        for _, budget in budget_rows.iterrows():
            spent = expenses.loc[expenses["category"] == budget["category"], "amount"].sum()
            ratio = spent / budget["amount"]
            if ratio >= 1:
                advice.append(("error", f"Ngân sách **{budget['category']}** đã vượt hạn mức {fmt(spent - budget['amount'])}. Tạm dừng chi trong danh mục này hoặc điều chỉnh hạn mức nếu kế hoạch thay đổi."))
            elif ratio >= .8:
                advice.append(("warning", f"Ngân sách **{budget['category']}** đã dùng {ratio:.0%}. Còn {fmt(budget['amount'] - spent)} cho phần còn lại của tháng."))

        try:
            previous_month = (pd.Period(month, freq="M") - 1).strftime("%Y-%m")
            previous = in_month(df, previous_month)
            prev_expense = previous.loc[previous["type"] == "Chi", "amount"].sum()
            if prev_expense > 0:
                change = (expense - prev_expense) / prev_expense
                if change >= .2:
                    advice.append(("warning", f"Tổng chi cao hơn tháng trước **{change:.0%}**. Kiểm tra giao dịch bất thường hoặc chi phí sự kiện."))
                elif change <= -.2:
                    advice.append(("success", f"Tổng chi thấp hơn tháng trước **{abs(change):.0%}**. Duy trì các thay đổi đã giúp bạn giảm chi."))
        except (ValueError, TypeError):
            pass

        if not advice:
            advice.append(("success", "Tình hình thu chi đang cân bằng và chưa có hạn mức nào cần chú ý. Tiếp tục ghi nhận giao dịch để theo dõi chính xác."))
        for level, message in advice:
            getattr(st, level)(message)

with tab2:
    st.subheader("Giao dịch")
    with st.expander("Thêm danh mục"):
        with st.form("add_cat", clear_on_submit=True):
            a, b = st.columns(2)
            cn = a.text_input("Tên danh mục")
            ct = b.selectbox("Áp dụng cho", ["Chi", "Thu"])
            if st.form_submit_button("Tạo danh mục"):
                if cn.strip():
                    add_cat(db, cn.strip(), ct)
                    st.success("Đã tạo danh mục.")
                    st.rerun()
                else:
                    st.error("Tên danh mục không được để trống")

    with st.expander("Thêm giao dịch", expanded=df.empty):
        n = st.session_state.get("tx_n", 0)
        a, b, c = st.columns(3)
        typ = a.selectbox("Loại", ["Chi", "Thu"], key=f"typ_add_{n}")
        cats = get_data(db, "category", typ)
        cat = (b.selectbox("Danh mục", cats, key=f"cat_add_{n}") if cats
               else b.text_input("Danh mục mới", key=f"cat_new_{n}"))
        day = c.date_input("Ngày", value=today, key=f"day_add_{n}")
        amt = money_input("Số tiền (₫)", f"amt_add_{n}")
        note = st.text_input("Ghi chú", key=f"note_add_{n}")
        if st.button("Lưu giao dịch"):
            if amt <= 0 or not cat:
                st.error("Nhập số tiền lớn hơn 0 và chọn danh mục.")
            else:
                try:
                    save_tx(db, day, typ, cat, amt, note)
                    st.session_state.tx_n = n + 1
                    st.rerun()
                except ValueError as e:
                    st.error(str(e))

    with st.expander("Lọc và tìm giao dịch"):
        if not df.empty:
            lo, hi = df["date"].min().date(), df["date"].max().date()
        else:
            lo, hi = today, today
        dates = st.date_input("Khoảng ngày", value=(lo, hi))
        q = st.text_input("Tìm trong ghi chú hoặc danh mục")
        kinds = st.multiselect("Loại giao dịch", ["Thu", "Chi"], default=["Thu", "Chi"])
    view = df.copy()
    
    if not view.empty:
        if len(dates) == 2:
            view = view[(view["date"].dt.date >= dates[0]) & (view["date"].dt.date <= dates[1])]
        view = view[view["type"].isin(kinds)]
        if q:
            view = view[view["category"].str.contains(q, case=False, na=False) |
                        view["note"].str.contains(q, case=False, na=False)]
        st.dataframe(view[["id", "date", "type", "category", "amount", "note"]],
                     use_container_width=True, hide_index=True)
        
        ids = view["id"].tolist()
        if ids:
            with st.expander("Sửa hoặc xóa giao dịch"):
                tid = st.selectbox("Chọn mã giao dịch", ids)
                row = view[view["id"] == tid].iloc[0]
                a, b, c = st.columns(3)
                et = a.selectbox("Loại", ["Chi", "Thu"], index=["Chi", "Thu"].index(row["type"]),key=f"et_{tid}")
                ecats = get_data(db, "category", et)
                ec = (b.selectbox("Danh mục", ecats,
                                index=ecats.index(row["category"]) if row["category"] in ecats else 0,
                                key=f"ec_{tid}")
                      if ecats else b.text_input("Danh mục", row["category"], key=f"ec_{tid}"))
                ed = c.date_input("Ngày", value=row["date"].date(), key=f"ed_{tid}")
                ea = money_input("Số tiền (₫)", f"amt_edit_{tid}", default=int(row["amount"]))
                en = st.text_input("Ghi chú", row["note"] or "", key=f"en_{tid}")
                x, y = st.columns(2)
                save = x.button("Cập nhật")
                delete = y.button("Xóa giao dịch")
                if save:
                    if ea <= 0:
                        st.error("Số tiền phải lớn hơn 0!")
                    else:
                        try:
                            update_tx(db, tid, ed, et, ec, ea, en)
                            st.session_state.pop(f"amt_edit_{tid}", None)
                            st.rerun()
                        except ValueError as e:
                            st.error(str(e))
                if delete:
                    del_tx(db, tid)
                    st.session_state.pop(f"amt_edit_{tid}", None)
                    st.rerun()
    else:
        st.info("Chưa có giao dịch")

with tab3:
    st.subheader("Chat-to-Log · nhập nhiều giao dịch")
    st.caption("Nhập các khoản phân tách bằng dấu phẩy hoặc xuống dòng; ví dụ: Ăn sáng 45k, đổ xăng 60k, mua sách 180k, nhận lương 18 triệu")
    sentence = st.text_area("Nội dung", key="chat_log")
    if st.button("Tách giao dịch"):
        parsed = []
        failed_parts = []
        for part in re.split(r"[,;\n]+", sentence):
            match = re.search(r"(?P<label>.*?)(?P<amount>\d[\d.,]*)\s*(?P<unit>k|nghìn|ngàn|ngan|tr|triệu|đ|đồng)?\s*$", part.strip(), re.I)
            if not match or not match.group("label").strip():
                if part.strip():
                    failed_parts.append(part.strip())
                continue
            label = match.group("label").strip()
            try:
                amount = parse_chat_amount(match.group("amount"), match.group("unit"))
            except ValueError:
                failed_parts.append(part.strip())
                continue
            typ = infer_chat_type(label)
            parsed.append({"Ghi chú": label, "Số tiền": amount, "Danh mục": infer_chat_category(label, typ), "Loại": typ})
        st.session_state.chat_rows = parsed
        st.session_state.chat_failed_parts = failed_parts
    if st.session_state.get("chat_failed_parts"):
        st.warning("Chưa tách được, vui lòng thêm mô tả và số tiền: " + "; ".join(st.session_state.chat_failed_parts))
    if st.session_state.get("chat_rows"):
        st.caption("Loại Thu/Chi được dự đoán từ câu nhập; bạn có thể đổi bằng danh sách chọn.")
        chat_df = st.data_editor(
            pd.DataFrame(st.session_state.chat_rows), num_rows="dynamic", hide_index=True, key="chat_editor",
            column_config={
                "Loại": st.column_config.SelectboxColumn("Loại", options=["Chi", "Thu"], required=True),
                "Danh mục": st.column_config.SelectboxColumn("Danh mục", options=sorted(set(get_data(db, "category", "Chi") + get_data(db, "category", "Thu"))), required=True),
                "Số tiền": st.column_config.NumberColumn("Số tiền (₫)", min_value=1, step=1000, required=True),
            },
        )
        event = st.text_input("Gắn nhãn sự kiện / chuyến đi (không bắt buộc)", placeholder="VD: Đà Lạt 2026")
        chat_day = st.date_input("Ngày ghi nhận", value=today, key="chat_day")
        if st.button("Xác nhận và lưu"):
            records = []
            for _, row in chat_df.iterrows():
                if pd.isna(row["Số tiền"]) or float(row["Số tiền"]) <= 0:
                    st.error("Mỗi giao dịch cần có số tiền lớn hơn 0.")
                    break
                note = str(row["Ghi chú"])
                if event.strip():
                    note = f"[{event.strip()}] {note}"
                records.append({"date": chat_day, "type": row["Loại"], "category": str(row["Danh mục"]), "amount": float(row["Số tiền"]), "note": note})
            if records and len(records) == len(chat_df):
                try:
                    add_transactions(db, pd.DataFrame(records))
                except ValueError as e:
                    st.error(str(e))
                else:
                    st.success(f"Đã lưu {len(records)} giao dịch. Tổng quan và biểu đồ sẽ được tải lại.")
                    st.session_state.chat_rows = []
                    st.session_state.chat_failed_parts = []
                    st.rerun()

    st.subheader("Quét hóa đơn")
    receipt = st.file_uploader("Tải ảnh hóa đơn để xem và nhập chi tiết", type=["png", "jpg", "jpeg"], key="receipt")
    if receipt:
        st.image(receipt, caption="Ảnh hóa đơn đã tải lên", width=500)
        st.info("OCR chưa được cấu hình trong môi trường này. Bạn có thể dùng khu vực nhập nhanh phía trên để nhập các dòng trên hóa đơn và xác nhận trước khi lưu.")

    st.subheader("Giao dịch gắn sự kiện")
    events = df[df["note"].fillna("").str.match(r"^\[.+\]")].copy() if not df.empty else df
    if not events.empty:
        events["Sự kiện"] = events["note"].str.extract(r"^\[([^\]]+)\]")
        st.dataframe(events[["date", "type", "category", "amount", "Sự kiện", "note"]], hide_index=True, use_container_width=True)
    else:
        st.caption("Các khoản có nhãn sự kiện sẽ xuất hiện riêng ở đây.")

with tab4:
    st.subheader("Sao lưu và khôi phục CSV")
    st.write("Ngân sách được tính lại từ các giao dịch Thu và Chi trong CSV sao lưu.")
    txs, cats, budgets = get_backup(db)
    st.download_button(
        "Xuất toàn bộ dữ liệu",
        backup_csv(txs, cats, budgets),
        "sao_luu_chi_tieu.csv",
        "text/csv",
        use_container_width=True,
    )
    st.download_button("Tải CSV mẫu giao dịch", csv_mau(), "mau_giao_dich.csv", "text/csv")
    export_xlsx = st.checkbox("Tạo thêm bản Excel (.xlsx)")
    if export_xlsx:
        from io import BytesIO
        output = BytesIO()
        with pd.ExcelWriter(output, engine="openpyxl") as writer:
            txs.to_excel(writer, sheet_name="Giao dịch", index=False)
            cats.to_excel(writer, sheet_name="Danh mục", index=False)
            budgets.to_excel(writer, sheet_name="Ngân sách", index=False)
        st.download_button("Xuất Excel", output.getvalue(), "sao_luu_chi_tieu.xlsx", "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet")

    file = st.file_uploader("Chọn CSV để nhập hoặc khôi phục", type="csv")
    if file:
        try:
            raw = pd.read_csv(file)
            cols = [str(c).strip().lower() for c in raw.columns]
            if "record_type" in cols:
                backup, bad = clean_backup(raw)
                bt, bc, bb = backup
                st.write(f"Bản sao lưu: {len(bt)} giao dịch, {len(bc)} danh mục, {len(bb)} mục ngân sách cũ; {bad} dòng lỗi.")
                if bad:
                    st.error("Có dòng sai định dạng hoặc thiếu danh mục. Không khôi phục để tránh mất dữ liệu.")
                else:
                    st.button("Khôi phục bản sao lưu")
                    try:
                        restore_backup(db, backup)
                        st.success("Đã khôi phục đầy đủ dữ liệu.")
                        st.rerun()
                    except ValueError as e:
                        st.error(str(e))
            else:
                clean, bad = clean_csv(raw)
                st.write(f"CSV giao dịch: {len(clean)} dòng hợp lệ, {bad} dòng lỗi.")
                st.dataframe(clean, use_container_width=True, hide_index=True)
                if st.button("Thêm các giao dịch hợp lệ", disabled=clean.empty):
                    try:
                        add_transactions(db, clean)
                        st.success(f"Đã nhập {len(clean)} giao dịch.")
                        st.rerun()
                    except ValueError as e:
                        st.error(str(e))
        except Exception as e:
            st.error(f"Không đọc được CSV: {e}.")
