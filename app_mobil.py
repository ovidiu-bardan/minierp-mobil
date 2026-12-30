import streamlit as st
import psycopg2
from datetime import date

st.set_page_config(
    page_title="MiniERP Casa",
    page_icon="🏠",
    layout="centered",
    initial_sidebar_state="collapsed"
)

def get_neon_url():
    raw_url = st.secrets["NEON_URL"].strip()
    if raw_url.startswith("psql "):
        raw_url = raw_url[5:].strip()
    return raw_url.strip("'").strip('"')

@st.cache_resource
def get_connection():
    return psycopg2.connect(get_neon_url())

def execute_query(query, params=None, fetch=False):
    conn = get_connection()
    try:
        with conn.cursor() as cur:
            cur.execute(query, params or ())
            if fetch:
                return cur.fetchall()
            conn.commit()
    except (psycopg2.OperationalError, psycopg2.InterfaceError):
        st.cache_resource.clear()
        conn = get_connection()
        with conn.cursor() as cur:
            cur.execute(query, params or ())
            if fetch:
                return cur.fetchall()
            conn.commit()

@st.cache_data(ttl=300)
def incarca_nomenclator_complet():
    rows = execute_query("""
        SELECT c.id, c.tip, c.nume, s.id, s.nume
        FROM categorii c
        JOIN subcategorii s ON s.id_categorie = c.id
        ORDER BY c.tip ASC, c.nume ASC, s.nume ASC
    """, fetch=True)
    return rows or []

@st.cache_data(ttl=60)
def incarca_ultimele_tranzactii():
    rows = execute_query("""
        SELECT t.id, t.data, c.tip, c.nume, s.nume, t.descriere, t.suma
        FROM tranzactii t
        JOIN categorii c ON t.id_categorie = c.id
        JOIN subcategorii s ON t.id_subcategorie = s.id
        ORDER BY t.id DESC
        LIMIT 15
    """, fetch=True)
    return rows or []

def verifica_parola():
    if "autentificat" not in st.session_state:
        st.session_state["autentificat"] = False

    if not st.session_state["autentificat"]:
        st.title("🔐 MiniERP Casa")
        parola_introdusa = st.text_input("Introdu parola de acces:", type="password")
        if st.button("Conectare", type="primary", use_container_width=True):
            if parola_introdusa == st.secrets["PAROLA_ACCES"]:
                st.session_state["autentificat"] = True
                st.rerun()
            else:
                st.error("Parolă incorectă!")
        st.stop()

verifica_parola()

st.title("🏠 MiniERP Casa")

tab_adauga, tab_istoric, tab_categorii = st.tabs([
    "➕ Adaugă Bon",
    "📋 Ultimele 15",
    "⚙️ Categorii"
])

nomenclator = incarca_nomenclator_complet()

# --- TAB 1: ADAUGARE RAPIDA CU FILTRE INSTANTANEE ---
with tab_adauga:
    if not nomenclator:
        st.warning("Nu există categorii în baza de date. Adaugă una în tab-ul Categorii.")
    else:
        data_tr = st.date_input("Data tranzacției", value=date.today())

        tipuri_disponibile = sorted(list(set(r[1] for r in nomenclator)))
        index_default = tipuri_disponibile.index("Cheltuiala") if "Cheltuiala" in tipuri_disponibile else 0
        tip_selectat = st.selectbox("Tip", tipuri_disponibile, index=index_default)

        categorii_filtrate = {}
        for r in nomenclator:
            if r[1] == tip_selectat:
                categorii_filtrate[r[2]] = r[0]

        nume_categorii = list(categorii_filtrate.keys())
        cat_selectata_nume = st.selectbox("Categorie", nume_categorii)
        id_cat_selectat = categorii_filtrate[cat_selectata_nume]

        subcategorii_filtrate = {}
        for r in nomenclator:
            if r[0] == id_cat_selectat:
                subcategorii_filtrate[r[4]] = r[3]

        nume_subcategorii = list(subcategorii_filtrate.keys())
        subcat_selectata_nume = st.selectbox("Subcategorie", nume_subcategorii)
        id_subcat_selectat = subcategorii_filtrate[subcat_selectata_nume]

        with st.form("formular_bon", clear_on_submit=True):
            descriere = st.text_input("Descriere (ex: Lidl, OMV, Factură Enel)")
            suma = st.number_input("Sumă (RON)", min_value=0.0, step=1.0, format="%.2f")
            trimis = st.form_submit_button("💾 Salvează Tranzacția", type="primary", use_container_width=True)

            if trimis:
                if not descriere.strip():
                    st.warning("Te rog completează descrierea!")
                elif suma <= 0:
                    st.warning("Suma trebuie să fie mai mare ca 0!")
                else:
                    execute_query("""
                        INSERT INTO tranzactii (data, id_categorie, id_subcategorie, descriere, suma)
                        VALUES (%s, %s, %s, %s, %s)
                    """, (str(data_tr), id_cat_selectat, id_subcat_selectat, descriere.strip(), float(suma)))
                    incarca_ultimele_tranzactii.clear()
                    st.success(f"Salvat: {descriere.strip()} — {suma:.2f} RON")

# --- TAB 2: ULTIMELE 15 TRANZACTII ---
with tab_istoric:
    col_ref, _ = st.columns([1, 2])
    with col_ref:
        if st.button("🔄 Actualizează", use_container_width=True):
            incarca_ultimele_tranzactii.clear()
            st.rerun()

    tranzactii = incarca_ultimele_tranzactii()
    if not tranzactii:
        st.info("Nu există tranzacții înregistrate încă.")
    else:
        for t in tranzactii:
            id_t, data_t, tip_t, cat_t, subcat_t, desc_t, suma_t = t
            culoare = "🔴" if tip_t == "Cheltuiala" else "🟢"
            with st.container(border=True):
                st.markdown(f"**{culoare} {desc_t}** — `{suma_t:.2f} RON`")
                st.caption(f"📅 {data_t} | {cat_t} → {subcat_t}")

# --- TAB 3: ADAUGARE CATEGORIE / SUBCATEGORIE NOUA ---
with tab_categorii:
    st.subheader("Adaugă în Nomenclator")
    with st.form("formular_nomenclator", clear_on_submit=True):
        tip_nou = st.selectbox("Tip", ["Cheltuiala", "Venit"])
        categorii_existente = sorted(list(set(r[2] for r in nomenclator if r[1] == tip_nou)))
        
        mod_cat = st.radio("Categorie:", ["Alege existentă", "Creează categorie nouă"], horizontal=True)
        if mod_cat == "Alege existentă" and categorii_existente:
            cat_noua = st.selectbox("Selectează categoria", categorii_existente)
        else:
            cat_noua = st.text_input("Nume categorie nouă (ex: Vacanță)")

        subcat_noua = st.text_input("Nume subcategorie nouă (ex: Cazare)")
        salveaza_nom = st.form_submit_button("➕ Adaugă în Baza de Date", use_container_width=True)

        if salveaza_nom:
            if not cat_noua.strip() or not subcat_noua.strip():
                st.warning("Completează atât categoria, cât și subcategoria!")
            else:
                cat_curata = cat_noua.strip()
                sub_curata = subcat_noua.strip()
                execute_query("""
                    INSERT INTO categorii (tip, nume)
                    VALUES (%s, %s)
                    ON CONFLICT (tip, nume) DO NOTHING
                """, (tip_nou, cat_curata))
                
                res = execute_query(
                    "SELECT id FROM categorii WHERE tip = %s AND nume = %s",
                    (tip_nou, cat_curata),
                    fetch=True
                )
                if res:
                    id_cat_nou = res[0][0]
                    execute_query("""
                        INSERT INTO subcategorii (id_categorie, nume)
                        VALUES (%s, %s)
                        ON CONFLICT (id_categorie, nume) DO NOTHING
                    """, (id_cat_nou, sub_curata))
                    incarca_nomenclator_complet.clear()
                    st.success(f"Adăugat: {tip_nou} → {cat_curata} → {sub_curata}")
                    st.rerun()
