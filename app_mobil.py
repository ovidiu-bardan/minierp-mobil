import streamlit as st
import psycopg2
from datetime import date

st.set_page_config(page_title="MiniERP Casa - Mobil", page_icon="🏠", layout="centered")

# --- AUTENTIFICARE SIMPLA ---
def verifica_parola():
    if "autentificat" not in st.session_state:
        st.session_state.autentificat = False

    if not st.session_state.autentificat:
        st.title("🔐 MiniERP Casa")
        parola_introdusa = st.text_input("Introdu parola familiei:", type="password")
        if st.button("Autentificare", use_container_width=True):
            parola_corecta = st.secrets.get("PAROLA_ACCES", "1234")
            if parola_introdusa == parola_corecta:
                st.session_state.autentificat = True
                st.rerun()
            else:
                st.error("Parola incorecta!")
        st.stop()

verifica_parola()

# --- CONEXIUNE NEON POSTGRESQL ---
def get_conn():
    return psycopg2.connect(st.secrets["NEON_URL"])

def obtine_tipuri():
    conn = get_conn()
    cur = conn.cursor()
    cur.execute("SELECT DISTINCT tip FROM categorii ORDER BY tip ASC")
    rez = [r[0] for r in cur.fetchall()]
    cur.close()
    conn.close()
    return rez

def obtine_categorii(tip):
    conn = get_conn()
    cur = conn.cursor()
    cur.execute("SELECT id, nume FROM categorii WHERE tip = %s ORDER BY nume ASC", (tip,))
    rez = {r[1]: r[0] for r in cur.fetchall()}
    cur.close()
    conn.close()
    return rez

def obtine_subcategorii(id_cat):
    if not id_cat:
        return {}
    conn = get_conn()
    cur = conn.cursor()
    cur.execute("SELECT id, nume FROM subcategorii WHERE id_categorie = %s ORDER BY nume ASC", (id_cat,))
    rez = {r[1]: r[0] for r in cur.fetchall()}
    cur.close()
    conn.close()
    return rez

# --- INTERFATA MOBILA (OPTIMIZATA PENTRU SAMSUNG FOLD 6) ---
st.title("🏠 MiniERP Casa")

tab_adauga, tab_ultimele, tab_nomenclator = st.tabs(["➕ Adaugă Bon", "📋 Ultimele 15", "⚙️ Categorii"])

with tab_adauga:
    data_tr = st.date_input("Data tranzacției", value=date.today())

    tipuri = obtine_tipuri()
    if not tipuri:
        st.warning("Nu există categorii în baza de date. Pornește mai întâi aplicația pe PC sau adaugă o categorie în tab-ul Categorii.")
        st.stop()

    tip_selectat = st.selectbox("Tip", tipuri)

    categorii_dict = obtine_categorii(tip_selectat)
    cat_nume = st.selectbox("Categorie", list(categorii_dict.keys()))
    id_cat = categorii_dict.get(cat_nume)

    subcategorii_dict = obtine_subcategorii(id_cat)
    sub_nume = st.selectbox("Subcategorie", list(subcategorii_dict.keys()))
    id_sub = subcategorii_dict.get(sub_nume)

    descriere = st.text_input("Descriere (ex: Lidl, OMV, Factură Enel)")
    suma = st.number_input("Sumă (RON)", min_value=0.0, step=1.0, format="%.2f")

    if st.button("💾 Salvează Tranzacția", type="primary", use_container_width=True):
        if not descriere.strip():
            st.warning("Te rog introdu o scurtă descriere!")
        elif suma <= 0:
            st.warning("Suma trebuie să fie mai mare ca 0!")
        elif not id_cat or not id_sub:
            st.warning("Selectează categoria și subcategoria!")
        else:
            conn = get_conn()
            cur = conn.cursor()
            cur.execute("""
                INSERT INTO tranzactii (data, id_categorie, id_subcategorie, descriere, suma)
                VALUES (%s, %s, %s, %s, %s)
            """, (str(data_tr), id_cat, id_sub, descriere.strip(), suma))
            conn.commit()
            cur.close()
            conn.close()
            st.success(f"Salvat: {descriere} — {suma:.2f} RON!")

with tab_ultimele:
    st.subheader("Ultimele tranzacții înregistrate")
    conn = get_conn()
    cur = conn.cursor()
    cur.execute("""
        SELECT t.data, c.tip, c.nume, s.nume, t.descriere, t.suma
        FROM tranzactii t
        JOIN categorii c ON t.id_categorie = c.id
        JOIN subcategorii s ON t.id_subcategorie = s.id
        ORDER BY t.data DESC, t.id DESC
        LIMIT 15
    """)
    randuri = cur.fetchall()
    cur.close()
    conn.close()

    if randuri:
        for d, tip, cat, sub, desc, s in randuri:
            culoare = "🟢" if tip == "Venit" else "🔴"
            st.markdown(f"**{culoare} {s:.2f} RON** — {desc}  \n*{d} | {cat} → {sub}*")
            st.divider()
    else:
        st.info("Nu există încă tranzacții salvate.")

with tab_nomenclator:
    st.subheader("Adaugă Categorie / Subcategorie nouă")
    tip_nou = st.selectbox("Tip nou", ["Cheltuiala", "Venit"], key="tip_nou")
    cat_existente = list(obtine_categorii(tip_nou).keys())
    mod_cat = st.radio("Categorie:", ["Alege existentă", "Creează nouă"], horizontal=True)

    if mod_cat == "Alege existentă" and cat_existente:
        cat_finala = st.selectbox("Selectează categoria", cat_existente)
    else:
        cat_finala = st.text_input("Nume categorie nouă")

    sub_finala = st.text_input("Nume subcategorie nouă")

    if st.button("Adaugă în Nomenclator", use_container_width=True):
        if cat_finala and cat_finala.strip() and sub_finala and sub_finala.strip():
            conn = get_conn()
            cur = conn.cursor()
            cur.execute("SELECT id FROM categorii WHERE tip = %s AND nume = %s", (tip_nou, cat_finala.strip()))
            row = cur.fetchone()
            if row:
                id_c = row[0]
            else:
                cur.execute("INSERT INTO categorii (tip, nume) VALUES (%s, %s) RETURNING id", (tip_nou, cat_finala.strip()))
                id_c = cur.fetchone()[0]

            cur.execute(
                "INSERT INTO subcategorii (id_categorie, nume) VALUES (%s, %s) ON CONFLICT DO NOTHING",
                (id_c, sub_finala.strip())
            )
            conn.commit()
            cur.close()
            conn.close()
            st.success(f"Adăugat: {cat_finala.strip()} → {sub_finala.strip()}")
        else:
            st.warning("Completează ambele câmpuri!")
