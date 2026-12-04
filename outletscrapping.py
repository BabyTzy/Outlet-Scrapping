"""Streamlit UI for finding potential Masuya outlet prospects with Google Places."""

import io
import os
from decimal import Decimal

import pandas as pd
import requests
import streamlit as st


PLACES_URL = "https://places.googleapis.com/v1/places:searchText"
SECTORS = {
    "Retail Outlet": "retail store",
    "Food Service": "food service business",
    "Restaurant": "restaurant",
    "Pho restaurant": "Pho restaurant",
    "Wok restaurant": "Wok restaurant",
    "Arab restaurant": "Arab restaurant",
    "Restaurant supply store": "Restaurant supply store",
    "Fish restaurant": "Fish restaurant",
    "Thai restaurant": "Thai restaurant",
    "Asian restaurant": "Asian restaurant",
    "Indian restaurant": "Indian restaurant",
    "German restaurant": "German restaurant",
    "French restaurant": "French restaurant",
    "Halal restaurant": "Halal restaurant",
    "Pizza restaurant": "Pizza restaurant",
    "Ramen restaurant": "Ramen restaurant",
    "Buffet restaurant": "Buffet restaurant",
    "Family restaurant": "Family restaurant",
    "Vegan restaurant": "Vegan restaurant",
    "Rice restaurant": "Rice restaurant",
    "Sushi restaurant": "Sushi restaurant",
    "dimsum": "dimsum restaurant",
    "Japanese restaurant": "Japanese restaurant",
    "Authentic Japanese restaurant": "Authentic Japanese restaurant",
    "Chinese restaurant": "Chinese restaurant",
    "Delivery Chinese restaurant": "Delivery Chinese restaurant",
    "Lounge Bar": "Lounge Bar",
    "KTV": "KTV",
    "Karaoke": "Karaoke",
    "Karaoke bar": "Karaoke bar",
    "Bar": "Bar",
    "Bar & grill": "Bar and grill",
    "Depot": "Depot restaurant",
    "Hotel": "Hotel",
    "Inn": "Inn",
    "Villa": "Villa",
    "Resort hotel": "Resort hotel",
    "Dog café": "Dog cafe",
    "Pujasera": "Pujasera food court",
    "Café": "Cafe",
    "Rumah Makan": "Rumah Makan",
    "Kafe": "Kafe",
    "Coffee shop": "Coffee shop",
    "Coffee roasters": "Coffee roasters",
    "Kedai Kopi": "Kedai Kopi",
    "Roastery": "Coffee roastery",
    "Katering": "Katering",
    "Hamburger restaurant": "Hamburger restaurant",
    "Burger": "Burger restaurant",
    "Pizza delivery": "Pizza delivery",
    "Catering food and drink supplier": "Catering food and drink supplier",
    "Catering": "Catering service",
    "Italian restaurant": "Italian restaurant",
    "Korean restaurant": "Korean restaurant",
    "Vietnamese restaurant": "Vietnamese restaurant",
    "Thailand Restaurant": "Thailand Restaurant",
    "Vegetarian restaurant": "Vegetarian restaurant",
    "Bakery": "Bakery",
    "Bakery equipment": "Bakery equipment store",
    "Pastry shop": "Pastry shop",
    "Pastry": "Pastry shop",
    "Cake shop": "Cake shop",
    "Cupcake shop": "Cupcake shop",
    "Pancake restaurant": "Pancake restaurant",
    "Middle East Restaurant": "Middle Eastern restaurant",
    "Patisserie": "Patisserie",
    "Gelato": "Gelato shop",
    "Pub": "Pub",
    "Bistro": "Bistro",
    "restoran": "restoran",
    "Minimarket": "Minimarket",
    "Supermarket": "Supermarket",
    "Chinese supermarket": "Chinese supermarket",
    "Swalayan": "Swalayan",
    "Hypermarket": "Hypermarket",
    "Toserba": "Toserba",
    "Frozen food store": "Frozen food store",
    "Frozen Food": "Frozen Food store",
    "Toko Bahan Kue": "Toko Bahan Kue",
    "tobaku": "toko bahan kue",
    "Bungalow": "Bungalow",
    "Cottage": "Cottage",
    "bbq": "BBQ restaurant",
    "Japanese Food": "Japanese food restaurant",
    "Chinese Food": "Chinese food restaurant",
    "Western Food": "Western food restaurant",
    "Indonesian Food": "Indonesian food restaurant",
    "Korean Food": "Korean food restaurant",
    "Vietnamese Food": "Vietnamese food restaurant",
    "Thailand Food": "Thai food restaurant",
    "Middle Eastern Food": "Middle Eastern food restaurant",
    "Tea house": "Tea house",
    "Tea store": "Tea store",
}
FIELD_MASK = (
    "places.id,places.displayName,places.formattedAddress,places.location,"
    "places.priceLevel,places.priceRange,nextPageToken"
)
PLACES_PAGE_SIZE = 20
MAX_PAGES_PER_SECTOR = 3


def search_places(api_key, area, sectors, extra_keyword, sector_queries):
    """Fetch all available Google Places pages per sector and de-duplicate."""
    headers = {
        "Content-Type": "application/json",
        "X-Goog-Api-Key": api_key,
        "X-Goog-FieldMask": FIELD_MASK,
    }
    results = {}
    errors = []

    for sector in sectors:
        query_parts = [
            extra_keyword.strip(), sector_queries[sector], f"in {area.strip()}"
        ]
        query = " ".join(part for part in query_parts if part)
        payload = {
            "textQuery": query,
            "pageSize": PLACES_PAGE_SIZE,
            "languageCode": "id",
            "regionCode": "ID",
        }

        try:
            page_number = 0
            while page_number < MAX_PAGES_PER_SECTOR:
                response = requests.post(
                    PLACES_URL, headers=headers, json=payload, timeout=30
                )
                response.raise_for_status()
                page_data = response.json()
                for place in page_data.get("places", []):
                    place_id = place.get("id")
                    if not place_id:
                        continue

                    location = place.get("location", {})
                    results.setdefault(
                        place_id,
                        {
                            "Sektor": sector,
                            "Nama Outlet": place.get("displayName", {}).get("text", "-"),
                            "Alamat": place.get("formattedAddress", "-"),
                            "Latitude": location.get("latitude"),
                            "Longitude": location.get("longitude"),
                            "Level Harga": format_price_level(
                                place.get("priceLevel")
                            ),
                            "Rentang Harga": format_price_range(
                                place.get("priceRange")
                            ),
                            "Place ID": place_id,
                            "Google Maps": (
                                "https://www.google.com/maps/search/?api=1"
                                f"&query_place_id={place_id}"
                            ),
                        },
                    )

                next_page_token = page_data.get("nextPageToken")
                page_number += 1
                if not next_page_token:
                    break
                payload["pageToken"] = next_page_token
        except requests.exceptions.RequestException as error:
            if error.response is not None and error.response.status_code == 429:
                errors.append(
                    f"{sector}: kuota harian Google Places sudah habis (HTTP 429). "
                    "Pencarian dihentikan agar tidak mengirim request tambahan. "
                    "Coba lagi setelah kuota direset atau naikkan kuota di Google Cloud Console."
                )
                return list(results.values()), errors
            detail = error.response.text if error.response is not None else str(error)
            errors.append(f"{sector}: {detail[:500]}")
        except (ValueError, KeyError) as error:
            errors.append(f"{sector}: respons API tidak dapat dibaca ({error})")

    return list(results.values()), errors


def format_price_level(price_level):
    """Convert Google's price-level enum to a readable Indonesian label."""
    labels = {
        "PRICE_LEVEL_FREE": "Gratis",
        "PRICE_LEVEL_INEXPENSIVE": "Murah",
        "PRICE_LEVEL_MODERATE": "Sedang",
        "PRICE_LEVEL_EXPENSIVE": "Mahal",
        "PRICE_LEVEL_VERY_EXPENSIVE": "Sangat mahal",
        "PRICE_LEVEL_UNSPECIFIED": "Tidak tersedia",
    }
    return labels.get(price_level, "-")


def format_money(money):
    """Format a Google Places Money object using Indonesian separators."""
    if not isinstance(money, dict):
        return ""

    currency = money.get("currencyCode", "")
    amount = Decimal(str(money.get("units", 0))) + (
        Decimal(str(money.get("nanos", 0))) / Decimal(1_000_000_000)
    )
    formatted_amount = format(amount, ",.2f").rstrip("0").rstrip(".")
    formatted_amount = formatted_amount.replace(",", "_").replace(".", ",")
    formatted_amount = formatted_amount.replace("_", ".")
    return f"{currency} {formatted_amount}".strip()


def format_price_range(price_range):
    """Format the low/high prices returned by Google Places, when available."""
    if not isinstance(price_range, dict):
        return "-"

    start_price = format_money(price_range.get("startPrice"))
    end_price = format_money(price_range.get("endPrice"))
    if start_price and end_price:
        return f"{start_price} – {end_price}"
    return start_price or end_price or "-"


def make_demo_places(area, sectors):
    """Return clearly labeled sample rows for a free UI-only preview."""
    rows = []
    for sector in sectors:
        for index in range(1, 3):
            rows.append(
                {
                    "Sektor": sector,
                    "Nama Outlet": f"Contoh {sector} {index} (DEMO)",
                    "Alamat": f"Data simulasi untuk {area}",
                    "Latitude": None,
                    "Longitude": None,
                    "Level Harga": "Sedang" if index == 1 else "Murah",
                    "Rentang Harga": (
                        "IDR 20.000 – IDR 80.000 (SIMULASI)"
                        if index == 1 else "IDR 10.000 – IDR 40.000 (SIMULASI)"
                    ),
                    "Place ID": f"DEMO-{sector.replace(' ', '-').upper()}-{index}",
                    "Google Maps": "",
                }
            )
    return rows


def make_excel(rows):
    fieldnames = [
        "Sektor", "Nama Outlet", "Alamat", "Latitude", "Longitude",
        "Level Harga", "Rentang Harga", "Place ID", "Google Maps",
    ]
    dataframe = pd.DataFrame(rows, columns=fieldnames)
    output = io.BytesIO()
    with pd.ExcelWriter(output, engine="xlsxwriter") as writer:
        dataframe.to_excel(writer, index=False, sheet_name="Daftar Outlet")
        worksheet = writer.sheets["Daftar Outlet"]
        header_format = writer.book.add_format(
            {"bold": True, "bg_color": "#102d4f", "font_color": "#ffffff"}
        )
        for column_index, column_name in enumerate(fieldnames):
            worksheet.write(0, column_index, column_name, header_format)
            values = dataframe[column_name].fillna("").astype(str)
            width = min(max([len(column_name), *values.map(len).tolist()]) + 2, 42)
            worksheet.set_column(column_index, column_index, width)
        worksheet.freeze_panes(1, 0)
        worksheet.autofilter(0, 0, len(dataframe), len(fieldnames) - 1)
    return output.getvalue()


st.set_page_config(
    page_title="Masuya | Outlet Prospect Finder",
    page_icon="📍",
    layout="wide",
    initial_sidebar_state="expanded",
)

if "sector_queries" not in st.session_state:
    st.session_state.sector_queries = SECTORS.copy()
else:
    st.session_state.sector_queries = {
        **SECTORS,
        **st.session_state.sector_queries,
    }

badge_color = st.session_state.get("badge_color", "#d94555")
badge_rgb = tuple(int(badge_color[index : index + 2], 16) for index in (1, 3, 5))
badge_luminance = (
    0.299 * badge_rgb[0] + 0.587 * badge_rgb[1] + 0.114 * badge_rgb[2]
)
badge_text_color = "#ffffff" if badge_luminance < 145 else "#17212b"

st.markdown(
    """
    <style>
      .stApp { background: #f5f7fb; }
      .block-container { padding-top: 2rem; max-width: 1440px; }
      .hero { padding: 1.5rem 1.8rem; border-radius: 18px; color: white;
        background: linear-gradient(120deg, #102d4f, #176b70); margin-bottom: 1.3rem; }
      .hero h1 { margin: 0; font-size: 2rem; color: #ffffff !important; }
      .hero p { margin: .45rem 0 0; opacity: .92; color: #ffffff !important; }
      .stApp h1, .stApp h2, .stApp h3 { color: #1f2937 !important; }
      [data-testid="stMetric"] {
        background: #ffffff;
        padding: 1rem;
        border: 1px solid #e8edf3;
        border-radius: 14px;
      }
            [data-testid="stMetricLabel"], [data-testid="stMetricLabel"] * {
        color: #64748b !important;
      }
            [data-testid="stMetricValue"], [data-testid="stMetricValue"] * {
        color: #102d4f !important;
      }
      [data-testid="stDownloadButton"] button {
        background-color: #176b70 !important;
        border: 1px solid #176b70 !important;
        color: #ffffff !important;
        transition: background-color .15s ease, border-color .15s ease;
      }
      [data-testid="stDownloadButton"] button * {
        color: #ffffff !important;
      }
      [data-testid="stDownloadButton"] button:hover {
        background-color: #102d4f !important;
        border-color: #102d4f !important;
      }
      [data-testid="stDownloadButton"] button:hover * {
        color: #ffffff !important;
      }
      [data-testid="stDownloadButton"] button:focus,
      [data-testid="stDownloadButton"] button:active {
        color: #ffffff !important;
        box-shadow: 0 0 0 3px rgba(23, 107, 112, .25) !important;
      }
      [data-baseweb="tag"] {
        background-color: __BADGE_COLOR__ !important;
        border-color: __BADGE_COLOR__ !important;
      }
      [data-baseweb="tag"] span,
      [data-baseweb="tag"] svg { color: __BADGE_TEXT_COLOR__ !important;
        fill: __BADGE_TEXT_COLOR__ !important; }
    </style>
    """.replace("__BADGE_COLOR__", badge_color).replace(
        "__BADGE_TEXT_COLOR__", badge_text_color
    ),
    unsafe_allow_html=True,
)

st.markdown(
    '<div class="hero"><h1>📍 Masuya Outlet Prospect Finder</h1>'
    '<p>Temukan calon outlet Retail, Food Service, dan Restaurant berdasarkan area.</p></div>',
    unsafe_allow_html=True,
)

with st.sidebar:
    st.header("Kriteria pencarian")
    st.color_picker("Warna badge", value=badge_color, key="badge_color")
    mode = st.radio("Mode penggunaan", ["Demo gratis", "Google Places API"])
    api_key = ""
    if mode == "Google Places API":
        api_key = st.text_input(
            "Google Maps API Key",
            value=os.getenv("GOOGLE_MAPS_API_KEY", ""),
            type="password",
            help="Key hanya dipakai untuk sesi ini. Bisa juga diatur lewat environment variable.",
        )
    area = st.text_input("Kota / area", value="Surabaya, Indonesia")
    with st.expander("Tambah jenis outlet"):
        new_sector_name = st.text_input("Nama jenis outlet", key="new_sector_name")
        new_sector_query = st.text_input(
            "Kata kunci pencarian Google", key="new_sector_query",
            help="Contoh: pharmacy, bakery, atau pet shop.",
        )
        st.caption("Jenis tambahan berlaku selama sesi Streamlit ini.")
        if st.button("Tambah jenis", use_container_width=True):
            name = new_sector_name.strip()
            query = new_sector_query.strip()
            existing_names = {
                sector.casefold() for sector in st.session_state.sector_queries
            }
            if not name or not query:
                st.error("Nama jenis dan kata kunci wajib diisi.")
            elif name.casefold() in existing_names:
                st.error("Jenis outlet tersebut sudah tersedia.")
            else:
                st.session_state.sector_queries[name] = query
                st.rerun()

    sectors = st.multiselect(
        "Jenis outlet",
        options=list(st.session_state.sector_queries),
        default=["Retail Outlet", "Food Service", "Restaurant"],
    )
    extra_keyword = st.text_input(
        "Kata kunci tambahan", placeholder="Contoh: supermarket, bakery, cafe"
    )
    search_clicked = st.button("🔎 Cari outlet", type="primary", use_container_width=True)
    if mode == "Demo gratis":
        st.caption("Mode demo memakai data simulasi dan tidak memanggil Google API.")
    else:
        st.caption(
            "Mengambil semua halaman yang tersedia (maksimum 60 hasil per jenis). "
            "Setiap halaman tambahan dapat menambah biaya. Field harga memakai "
            "tier Enterprise dan mungkin menaikkan biaya Google Places API."
        )

if "outlet_results" not in st.session_state:
    st.session_state.outlet_results = []

if search_clicked:
    if not area.strip():
        st.sidebar.error("Kota atau area wajib diisi.")
    elif not sectors:
        st.sidebar.error("Pilih minimal satu jenis outlet.")
    elif mode == "Demo gratis":
        st.session_state.outlet_results = make_demo_places(area.strip(), sectors)
        st.session_state.search_errors = []
        st.session_state.searched_area = area
        st.session_state.is_demo = True
    elif not api_key:
        st.sidebar.error("Masukkan Google Maps API Key terlebih dahulu.")
    else:
        with st.spinner("Sedang mencari calon outlet..."):
            rows, errors = search_places(
                api_key, area, sectors, extra_keyword, st.session_state.sector_queries
            )
        st.session_state.outlet_results = rows
        st.session_state.search_errors = errors
        st.session_state.searched_area = area
        st.session_state.is_demo = False

if st.session_state.get("search_errors"):
    for error in st.session_state.search_errors:
        st.warning(f"Sebagian pencarian gagal — {error}")

rows = st.session_state.outlet_results
if rows:
    if st.session_state.get("is_demo"):
        st.warning("MODE DEMO — seluruh outlet di bawah adalah data simulasi, bukan prospek aktual.")
    dataframe = pd.DataFrame(rows)
    st.subheader(f"Hasil pencarian — {st.session_state.get('searched_area', area)}")
    metric_cols = st.columns(3)
    metric_cols[0].metric("Outlet ditemukan", len(rows))
    metric_cols[1].metric("Jenis outlet", dataframe["Sektor"].nunique())
    metric_cols[2].metric("Memiliki koordinat", int(dataframe["Latitude"].notna().sum()))

    sector_filter = st.multiselect(
        "Filter sektor", options=list(dataframe["Sektor"].unique()),
        default=list(dataframe["Sektor"].unique()),
    )
    filtered_rows = [row for row in rows if row["Sektor"] in sector_filter]
    filtered_df = pd.DataFrame(filtered_rows)

    tab_list, tab_map = st.tabs(["📋 Daftar outlet", "🗺️ Peta"])
    with tab_list:
        st.dataframe(
            filtered_df,
            use_container_width=True,
            hide_index=True,
            column_config={
                "Google Maps": st.column_config.LinkColumn("Google Maps", display_text="Buka peta ↗"),
                "Latitude": st.column_config.NumberColumn(format="%.5f"),
                "Longitude": st.column_config.NumberColumn(format="%.5f"),
                "Level Harga": st.column_config.TextColumn(
                    "Level harga", help="Kategori harga dari Google, jika tersedia."
                ),
                "Rentang Harga": st.column_config.TextColumn(
                    "Rentang harga", help="Rentang nominal dari Google, jika tersedia."
                ),
            },
        )
        st.download_button(
            "⬇️ Download Excel",
            data=make_excel(filtered_rows),
            file_name="masuya_outlet_prospects.xlsx",
            mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
            disabled=not filtered_rows,
        )
    with tab_map:
        map_df = filtered_df.dropna(subset=["Latitude", "Longitude"])
        if map_df.empty:
            st.info("Koordinat tidak tersedia untuk hasil yang dipilih.")
        else:
            st.map(map_df.rename(columns={"Latitude": "latitude", "Longitude": "longitude"}))

    st.caption(
        "Data berasal dari Google Places; verifikasi kecocokan outlet dan potensi bisnis "
        "sebelum ditindaklanjuti. Aplikasi mengambil semua halaman yang tersedia, "
        "maksimum 60 hasil per jenis outlet sesuai batas Google Places."
    )
else:
    st.info("Atur kriteria di panel kiri, lalu pilih **Cari outlet** untuk memulai.")
