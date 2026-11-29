"""Dashboard NusaMarket: kinerja seller dan pengiriman."""
import os

import pandas as pd
import plotly.express as px
import streamlit as st
from sqlalchemy import create_engine, text
from sqlalchemy.engine import URL
from sqlalchemy.exc import OperationalError

BLUE, ORANGE = "#2a78d6", "#eb6834"

# peran -> (akun database, panel yang boleh dilihat)
ROLES = {
    "Manajer operasional": ("manajer_ops", ["Keterlambatan", "Dampak ke rating"]),
    "Tim seller management": ("tim_seller", ["Seller sering terlambat", "Seller berisiko"]),
    "Tim customer experience": ("tim_cx", ["Keluhan pembeli", "Dampak ke rating"]),
    "Analis": ("analis", ["Keterlambatan", "Seller sering terlambat", "Dampak ke rating",
                          "Keluhan pembeli", "Seller berisiko", "Data quality"]),
    "Admin data": ("admin_data", ["Data quality"]),
}

st.set_page_config(page_title="NusaMarket Monitoring", layout="wide")


@st.cache_resource
def make_engine(user, password):
    return create_engine(URL.create(
        "postgresql+psycopg2", username=user, password=password,
        host=os.getenv("DB_HOST", "localhost"), port=int(os.getenv("DB_PORT", "5432")),
        database=os.environ["DB_NAME"]), pool_pre_ping=True)


def query(sql):
    return pd.read_sql(text(sql), make_engine(*st.session_state.login))


def login_page():
    st.title("NusaMarket Monitoring")
    with st.form("form_masuk"):
        role = st.selectbox("Peran", list(ROLES))
        password = st.text_input("Password", type="password")
        if st.form_submit_button("Masuk"):
            user = ROLES[role][0]
            try:  # password diperiksa langsung oleh PostgreSQL
                with make_engine(user, password).connect():
                    pass
            except OperationalError:
                st.error("Password salah, atau database/ETL belum dijalankan.")
                return
            st.session_state.role = role
            st.session_state.login = (user, password)
            st.rerun()


def pct(series):
    """Persentase True, baris yang belum diketahui tidak dihitung."""
    known = series.dropna()
    return 100 * known.astype(bool).mean() if len(known) else 0.0


def advice(message):
    st.info(f"**Rekomendasi:** {message}")


def show(fig, table):
    fig.update_layout(margin=dict(l=0, r=0, t=10, b=0), legend_title_text="")
    st.plotly_chart(fig, use_container_width=True)
    with st.expander("Lihat sebagai tabel"):
        st.dataframe(table, use_container_width=True, hide_index=True)


def apply_filters(df, filters):
    period, provinces, sellers = filters
    if period:
        df = df[(df.full_date >= period[0]) & (df.full_date <= period[1])]
    if provinces:
        df = df[df.province.isin(provinces)]
    if sellers:
        df = df[df.seller_id.isin(sellers)]
    return df


def sidebar_filters():
    role = st.session_state.role
    view = {"Tim seller management": "v_seller_orders"}.get(role, "v_orders")
    if role == "Admin data":
        return None, [], []
    options = query(f"SELECT DISTINCT province, seller_id, full_date FROM warehouse.{view}")
    st.sidebar.header("Filter")
    period = None
    if not st.sidebar.checkbox("Semua periode", value=True):
        low, high = options.full_date.min(), options.full_date.max()
        chosen = st.sidebar.date_input("Rentang tanggal order", (low, high), low, high)
        period = chosen if len(chosen) == 2 else None
    provinces = st.sidebar.multiselect("Wilayah (provinsi tujuan)", sorted(options.province.unique()))
    sellers = st.sidebar.multiselect("Seller", sorted(options.seller_id.unique()))
    return period, provinces, sellers


def panel_lateness(filters):
    df = apply_filters(query("SELECT * FROM warehouse.v_orders"), filters)
    if df.empty:
        st.warning("Tidak ada data untuk filter ini.")
        return
    a, b, c = st.columns(3)
    a.metric("Total order", f"{len(df):,}".replace(",", "."))
    b.metric("Terlambat kirim", f"{pct(df.is_late_ship):.1f}%")
    c.metric("Terlambat tiba", f"{pct(df.is_late_arrival):.1f}%")

    def summary(by):
        return pd.DataFrame([
            {by: key, "Terlambat kirim": round(pct(g.is_late_ship), 1),
             "Terlambat tiba": round(pct(g.is_late_arrival), 1), "Jumlah order": len(g)}
            for key, g in df.groupby(by)])

    names = ["Terlambat kirim", "Terlambat tiba"]
    st.subheader("Per bulan")
    monthly = summary("year_month")
    fig = px.line(monthly, x="year_month", y=names, markers=True, color_discrete_sequence=[BLUE, ORANGE],
                  labels={"year_month": "Bulan order", "value": "% order"})
    fig.update_xaxes(type="category")
    show(fig, monthly)
    st.caption("Bulan-bulan terakhir bisa belum lengkap karena sebagian order masih dalam perjalanan.")

    st.subheader("Per wilayah tujuan")
    region = summary("province").sort_values("Terlambat tiba")
    show(px.bar(region, y="province", x=names, orientation="h", barmode="group",
                color_discrete_sequence=[BLUE, ORANGE], labels={"province": "", "value": "% order"}), region)
    worst = region.iloc[-1]
    advice(f"Evaluasi jasa pengiriman ke {worst.province}, "
           f"{worst['Terlambat tiba']}% order di sana terlambat tiba.")


def seller_summary(filters):
    df = apply_filters(query("SELECT * FROM warehouse.v_seller_orders"), filters)
    rows = [{"Seller": sid, "Nama": g.seller_name.iloc[0], "Tier": g.tier.iloc[0], "Order": len(g),
             "Terlambat kirim": int(g.is_late_ship.eq(True).sum()),
             "% terlambat kirim": round(pct(g.is_late_ship), 1),
             "Rata-rata rating": round(g.score.mean(), 2), "Ulasan": int(g.score.count()),
             "Penjualan (Rp)": int(g.total_amount[g.order_status != "dibatalkan"].sum())}
            for sid, g in df.groupby("seller_id")]
    return pd.DataFrame(rows)


def panel_late_sellers(filters):
    sellers = seller_summary(filters)
    if sellers.empty:
        st.warning("Tidak ada data untuk filter ini.")
        return
    st.subheader("10 seller dengan keterlambatan kirim terbanyak")
    top = sellers.nlargest(10, "Terlambat kirim")
    fig = px.bar(top, y="Seller", x="Terlambat kirim", orientation="h", color_discrete_sequence=[BLUE],
                 hover_data=["Nama", "% terlambat kirim", "Rata-rata rating"])
    fig.update_yaxes(autorange="reversed")
    show(fig, top)

    st.subheader("Dampak ke rating")
    show(px.scatter(sellers[sellers.Ulasan >= 5], x="% terlambat kirim", y="Rata-rata rating",
                    hover_name="Nama", color_discrete_sequence=[BLUE]), sellers)
    st.caption("Satu titik satu seller (minimal 5 ulasan).")
    advice(f"Beri peringatan ke {top.iloc[0].Nama} ({top.iloc[0].Seller}), "
           f"{top.iloc[0]['Terlambat kirim']} order terlambat dikirim.")


def panel_rating(filters):
    df = apply_filters(query("SELECT * FROM warehouse.v_orders"), filters)
    df = df[df.score.notna() & df.is_late_arrival.notna()]
    if df.empty:
        st.warning("Tidak ada data untuk filter ini.")
        return
    st.subheader("Rating: tepat waktu dibanding terlambat tiba")
    table = (df.assign(Kelompok=df.is_late_arrival.map({True: "Terlambat", False: "Tepat waktu"}))
             .groupby("Kelompok").score.agg(["mean", "count"]).round(2).reset_index()
             .rename(columns={"mean": "Rata-rata rating", "count": "Jumlah ulasan"}))
    fig = px.bar(table, x="Kelompok", y="Rata-rata rating", text="Rata-rata rating",
                 color_discrete_sequence=[BLUE], range_y=[0, 5])
    fig.update_traces(width=0.4)
    show(fig, table)
    advice("Kabari pembeli lebih awal saat order diperkirakan terlambat, lalu pantau apakah rating membaik.")


def panel_complaints(filters):
    df = apply_filters(query("SELECT * FROM warehouse.v_complaints"), filters)
    if df.empty:
        st.warning("Tidak ada keluhan untuk filter ini.")
        return
    st.subheader("Kategori keluhan pada ulasan bintang 1-2")
    category = df.groupby("category").review_id.nunique().sort_values().reset_index(name="Jumlah ulasan")
    show(px.bar(category, y="category", x="Jumlah ulasan", orientation="h",
                color_discrete_sequence=[BLUE], labels={"category": ""}), category)
    st.subheader("Kata kunci terbanyak")
    words = df.groupby("keyword").size().nlargest(10).reset_index(name="Kemunculan")
    fig = px.bar(words, y="keyword", x="Kemunculan", orientation="h",
                 color_discrete_sequence=[BLUE], labels={"keyword": ""})
    fig.update_yaxes(autorange="reversed")
    show(fig, words)
    advice(f"Prioritaskan penanganan keluhan '{category.iloc[-1].category}', yang paling sering muncul.")


def panel_risky(filters):
    sellers = seller_summary(filters)
    if sellers.empty:
        st.warning("Tidak ada data untuk filter ini.")
        return
    st.subheader("Penjualan tinggi tetapi rating rendah")
    limit = st.slider("Batas rating rendah", 2.0, 4.5, 3.5, 0.1)
    high_sales = sellers["Penjualan (Rp)"].quantile(0.75)
    risky = sellers[(sellers["Penjualan (Rp)"] >= high_sales) & (sellers["Rata-rata rating"] < limit)
                    & (sellers.Ulasan >= 5)].sort_values("Penjualan (Rp)", ascending=False)
    st.caption("Penjualan tinggi = 25% seller teratas pada filter yang dipilih; minimal 5 ulasan.")
    st.dataframe(risky, use_container_width=True, hide_index=True)
    if risky.empty:
        advice("Tidak ada seller berisiko pada filter ini.")
    else:
        advice(f"Lakukan pembinaan pada {len(risky)} seller ini, mulai dari {risky.iloc[0].Nama}.")


def panel_quality(_filters):
    log = query("SELECT * FROM warehouse.etl_log ORDER BY run_id DESC LIMIT 10")
    dq = query("SELECT dimension AS aspek, rule AS aturan, stage, pass_pct FROM warehouse.dq_results "
               "WHERE run_id = (SELECT MAX(run_id) FROM warehouse.dq_results)")
    st.subheader("% baris yang lolos, run ETL terakhir")
    table = dq.pivot(index=["aspek", "aturan"], columns="stage", values="pass_pct").reset_index()
    st.dataframe(table[["aspek", "aturan", "sebelum", "sesudah"]], use_container_width=True, hide_index=True)
    st.subheader("Riwayat ETL")
    st.dataframe(log, use_container_width=True, hide_index=True)


PANELS = {
    "Keterlambatan": panel_lateness,
    "Seller sering terlambat": panel_late_sellers,
    "Dampak ke rating": panel_rating,
    "Keluhan pembeli": panel_complaints,
    "Seller berisiko": panel_risky,
    "Data quality": panel_quality,
}


def main_page():
    st.title("NusaMarket Monitoring")
    st.sidebar.write(f"Masuk sebagai **{st.session_state.role}**")
    if st.sidebar.button("Keluar"):
        st.session_state.clear()
        st.rerun()
    auto = st.sidebar.toggle("Refresh otomatis (30 detik)", value=True)
    filters = sidebar_filters()
    panel = st.radio("Panel", ROLES[st.session_state.role][1], horizontal=True, label_visibility="collapsed")

    @st.fragment(run_every=30 if auto else None)
    def live():
        last = query("SELECT MAX(finished_at) AS t FROM warehouse.etl_log").t.iloc[0]
        st.caption(f"Data terakhir diperbarui ETL: {last.tz_convert('Asia/Jakarta'):%d-%m-%Y %H:%M:%S} WIB")
        PANELS[panel](filters)

    live()


if "login" in st.session_state:
    main_page()
else:
    login_page()
