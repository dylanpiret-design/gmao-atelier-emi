import streamlit as st
import pandas as pd
from datetime import datetime
from fpdf import FPDF

# ==============================================================================
# CONFIGURATION DE LA PAGE
# ==============================================================================
st.set_page_config(
    page_title="GMAO Atelier EMI - Course de canards",
    page_icon="⚙️",
    layout="wide",
    initial_sidebar_state="expanded"
)

CODE_PIN_PROF = "102"  # <-- Modifiez votre code secret professeur ici
SPREADSHEET_ID = "1oD2UwgkRhyqv9tRd3DMcF3Y20deMAa3Y8hoKgHJ5AB8"
SHEET_URL = f"https://docs.google.com/spreadsheets/d/{SPREADSHEET_ID}/edit"
MACHINE_UAA5 = "Course de canards (UAA5-CANARDS-01)"

COLONNES_SHEET = [
    "ID_OT", "Date_Debut", "Date_Fin", "Cadre", "Email_Eleve", "Classe",
    "Machine", "Type", "LMRA", "Mesures_Elec", "Mesures_Pneu", "Compteur_h",
    "Anomalies", "Correction_Effectuee", "Etat_Machine", "Statut"
]

COLONNES_LMRA_SESSIONS = [
    "Date_Soumission", "Email_Eleve", "Classe", "Cadre",
    "Resume_LMRA", "Statut_LMRA", "Motif_Refus"
]

# ==============================================================================
# MÉMORISATION DE L'IDENTITÉ ÉLÈVE (SESSION & PARAMÈTRES URL)
# ==============================================================================
CLASSES_DISPO = ["6TQ", "5TQ", "4TQ"]

if "gmao_eleve_email" not in st.session_state:
    param_url = st.query_params.get("eleve", "")
    st.session_state["gmao_eleve_email"] = str(param_url).strip().lower() if param_url else ""

if "gmao_eleve_classe" not in st.session_state:
    param_cl = st.query_params.get("classe", "6TQ")
    st.session_state["gmao_eleve_classe"] = param_cl if param_cl in CLASSES_DISPO else "6TQ"


def sync_gmao_email():
    st.session_state["gmao_eleve_email"] = st.session_state.get("input_gmao_email", "").strip().lower()


def sync_gmao_classe():
    st.session_state["gmao_eleve_classe"] = st.session_state.get("input_gmao_classe", "6TQ")


# ==============================================================================
# UTILITAIRES : IDENTITÉ, STATUT CERTIFICATIF, AFFICHAGE LMRA & NETTOYAGE PDF
# ==============================================================================
def extraire_identite_email(email):
    """Extrait automatiquement le Prénom et le NOM depuis prenom.nom@domaine."""
    if not email or "@" not in email:
        return "Non renseigné", ""
    identifiant = email.strip().split("@")[0]
    if "." in identifiant:
        morceaux = identifiant.split(".")
        prenom = "-".join(p.capitalize() for p in morceaux[0].split("-"))
        nom = " ".join(morceaux[1:]).upper()
        return prenom, nom
    return identifiant.capitalize(), ""


def parser_statut_prof(statut_brut):
    """Sépare la décision du professeur et l'éventuelle justification stockée dans Statut."""
    s = str(statut_brut or "").strip()
    if "| Motif :" in s:
        dec, motif = s.split("| Motif :", 1)
        return dec.strip(), motif.strip()
    if "| Obs :" in s:
        dec, obs = s.split("| Obs :", 1)
        return dec.strip(), obs.strip()
    return s, ""


def afficher_resume_lmra_detaille(resume_str):
    """Affiche clairement point par point les réponses NON (A/B) et OUI (C) justifiées par l'élève."""
    blocs = str(resume_str or "").split(" | ")
    for bloc in blocs:
        bloc = bloc.strip()
        if not bloc:
            continue
        if "->" in bloc:
            titre_groupe, contenu = bloc.split("->", 1)
            st.markdown(f"**{titre_groupe.strip()} :**")
            items = [x.strip() for x in contenu.split(" ; ") if x.strip()]
            for item in items:
                if " : " in item:
                    q_part, j_part = item.split(" : ", 1)
                    st.markdown(f"- **{q_part.strip()}** → *{j_part.strip()}*")
                else:
                    st.markdown(f"- {item}")
        else:
            st.markdown(f"- ✅ *{bloc}*")


def nettoyer_pdf(texte):
    """Nettoie les emojis et caractères spéciaux pour compatibilité PDF latin-1."""
    if texte is None:
        return ""
    s = str(texte)
    remplacements = {
        "🟢": "[REUSSI / OK]",
        "🟠": "[RESERVE]",
        "🔴": "[RATE / ECHEC]",
        "⏳": "[EN ATTENTE]",
        "✔️": "[VALIDE]",
        "⚠️": "[!]",
        "→": "->",
        "—": "-",
        "–": "-",
        "’": "'",
        "œ": "oe",
        "Œ": "OE"
    }
    for k, v in remplacements.items():
        s = s.replace(k, v)
    return s.encode("latin-1", errors="replace").decode("latin-1")


# ==============================================================================
# GÉNÉRATION DU RAPPORT PDF A4 (POUR DOSSIER UAA5 ÉLÈVE)
# ==============================================================================
def generer_pdf_ot(ot):
    """Génère un rapport PDF complet sur une page A4 pour le dossier UAA5."""
    pdf = FPDF()
    pdf.add_page()
    pdf.set_auto_page_break(auto=True, margin=10)

    email = ot.get("Email_Eleve", "")
    prenom, nom = extraire_identite_email(email)
    nom_complet = f"{prenom} {nom}".strip()
    cadre_ot = str(ot.get("Cadre", "")).strip()
    decision_prof, justificatif_prof = parser_statut_prof(ot.get("Statut", ""))

    debut_str = str(ot.get("Date_Debut", ""))
    fin_str = str(ot.get("Date_Fin", ""))
    date_jour = debut_str[:10]
    heure_debut = debut_str[11:16] if len(debut_str) >= 16 else "N/A"
    heure_fin = fin_str[11:16] if len(fin_str) >= 16 else "N/A"
    duree_txt = ""
    try:
        dt_deb = datetime.strptime(debut_str[:16], "%Y-%m-%d %H:%M")
        dt_fin = datetime.strptime(fin_str[:16], "%Y-%m-%d %H:%M")
        date_jour = dt_deb.strftime("%d/%m/%Y")
        mins = max(0, int((dt_fin - dt_deb).total_seconds() // 60))
        duree_txt = f" ({mins} min)"
    except Exception:
        pass

    # --- EN-TÊTE ---
    pdf.set_fill_color(27, 54, 93)
    pdf.set_text_color(255, 255, 255)
    pdf.set_font("Helvetica", "B", 12.5)
    pdf.cell(0, 9, nettoyer_pdf("RAPPORT D'INTERVENTION GMAO - MAINTENANCE PREVENTIVE"), ln=True, align="C", fill=True)
    pdf.set_font("Helvetica", "", 9)
    pdf.cell(0, 5.8, nettoyer_pdf("Option EMI - College Notre-Dame Dinant - Mr PIRET (Referentiel UAA5)"), ln=True, align="C", fill=True)
    pdf.ln(3)

    # --- BLOC 1 : IDENTIFICATION & HORODATAGE ---
    pdf.set_text_color(27, 54, 93)
    pdf.set_font("Helvetica", "B", 9.8)
    pdf.cell(0, 5.5, nettoyer_pdf(f"1. IDENTIFICATION DE L'INTERVENTION ({ot.get('ID_OT', '')})"), ln=True)
    pdf.set_draw_color(27, 54, 93)
    pdf.line(10, pdf.get_y(), 200, pdf.get_y())
    pdf.ln(1.8)

    pdf.set_text_color(30, 30, 30)

    def ligne_double(lbl1, val1, lbl2, val2):
        pdf.set_font("Helvetica", "B", 8.8)
        pdf.cell(35, 5.2, nettoyer_pdf(lbl1))
        pdf.set_font("Helvetica", "", 8.8)
        pdf.cell(60, 5.2, nettoyer_pdf(val1))
        pdf.set_font("Helvetica", "B", 8.8)
        pdf.cell(38, 5.2, nettoyer_pdf(lbl2))
        pdf.set_font("Helvetica", "", 8.8)
        pdf.cell(0, 5.2, nettoyer_pdf(val2), ln=True)

    ligne_double("Eleve :", f"{nom_complet} ({ot.get('Classe', '')})", "Cadre pedagogique :", cadre_ot)
    ligne_double("Adresse e-mail :", email, "Equipement :", ot.get("Machine", ""))
    ligne_double("Date :", date_jour, "Compteur horaire :", str(ot.get("Compteur_h", "N/A")))
    ligne_double("Heure de debut :", heure_debut, "Heure de fin :", f"{heure_fin}{duree_txt}")
    ligne_double("Decision prof :", decision_prof, "", "")
    pdf.ln(2)

    # --- BLOC 2 : SÉCURITÉ / LMRA VOLTA ---
    pdf.set_text_color(27, 54, 93)
    pdf.set_font("Helvetica", "B", 9.8)
    pdf.cell(0, 5.5, nettoyer_pdf("2. ANALYSE DES RISQUES DE DERNIERE MINUTE (LMRA - VOLTA)"), ln=True)
    pdf.line(10, pdf.get_y(), 200, pdf.get_y())
    pdf.ln(1.8)

    pdf.set_text_color(30, 30, 30)
    pdf.set_font("Helvetica", "", 8.5)
    pdf.multi_cell(0, 4.6, nettoyer_pdf(ot.get("LMRA", "Non renseignee")), border=1)
    pdf.ln(2)

    # --- BLOC 3 : RELEVÉS MÉTROLOGIQUES ---
    pdf.set_text_color(27, 54, 93)
    pdf.set_font("Helvetica", "B", 9.8)
    pdf.cell(0, 5.5, nettoyer_pdf("3. RELEVES METROLOGIQUES & CONTROLES TECHNIQUES"), ln=True)
    pdf.line(10, pdf.get_y(), 200, pdf.get_y())
    pdf.ln(1.8)

    pdf.set_text_color(30, 30, 30)
    pdf.set_font("Helvetica", "B", 8.8)
    pdf.cell(0, 4.5, nettoyer_pdf("Controles electriques, thermiques et HMI :"), ln=True)
    pdf.set_font("Helvetica", "", 8.5)
    pdf.multi_cell(0, 4.6, nettoyer_pdf(ot.get("Mesures_Elec", "N/A")), border=1)
    pdf.ln(1.2)

    pdf.set_font("Helvetica", "B", 8.8)
    pdf.cell(0, 4.5, nettoyer_pdf("Controles pneumatiques, hydrauliques et mecaniques :"), ln=True)
    pdf.set_font("Helvetica", "", 8.5)
    pdf.multi_cell(0, 4.6, nettoyer_pdf(ot.get("Mesures_Pneu", "N/A")), border=1)
    pdf.ln(2)

    # --- BLOC 4 : DIAGNOSTIC, CORRECTIONS & STATUT FINAL ---
    pdf.set_text_color(27, 54, 93)
    pdf.set_font("Helvetica", "B", 9.8)
    pdf.cell(0, 5.5, nettoyer_pdf("4. ANOMALIES CONSTATEES, ACTIONS CORRECTIVES & REMISE EN SERVICE"), ln=True)
    pdf.line(10, pdf.get_y(), 200, pdf.get_y())
    pdf.ln(1.8)

    pdf.set_text_color(30, 30, 30)
    pdf.set_font("Helvetica", "B", 8.8)
    pdf.cell(0, 4.5, nettoyer_pdf("Anomalie(s) detectee(s) (detail par point) / Pieces a prevoir :"), ln=True)
    pdf.set_font("Helvetica", "", 8.5)
    pdf.multi_cell(0, 4.6, nettoyer_pdf(ot.get("Anomalies", "RAS")), border=1)
    pdf.ln(1.2)

    pdf.set_font("Helvetica", "B", 8.8)
    pdf.cell(0, 4.5, nettoyer_pdf("Action(s) corrective(s) realisee(s) sur place :"), ln=True)
    pdf.set_font("Helvetica", "", 8.5)
    pdf.multi_cell(0, 4.6, nettoyer_pdf(ot.get("Correction_Effectuee", "Aucune")), border=1)
    pdf.ln(1.8)

    pdf.set_fill_color(235, 242, 248)
    pdf.set_font("Helvetica", "B", 9)
    pdf.cell(0, 6.5, nettoyer_pdf(f"  STATUT FINAL DE L'EQUIPEMENT : {ot.get('Etat_Machine', '')}"), border=1, ln=True, fill=True)
    pdf.ln(2.5)

    # --- BLOC 5 : ÉVALUATION CERTIFICATIVE OFFICIELLE (SI CADRE = CERTIFICATIF) ---
    if cadre_ot.lower() == "certificatif":
        pdf.set_text_color(27, 54, 93)
        pdf.set_font("Helvetica", "B", 9.8)
        pdf.cell(0, 5.5, nettoyer_pdf("5. EVALUATION CERTIFICATIVE UAA5 (DECISION PROFESSEUR)"), ln=True)
        pdf.line(10, pdf.get_y(), 200, pdf.get_y())
        pdf.ln(1.8)

        est_rate = ("Échec" in decision_prof) or ("Raté" in decision_prof)
        est_reussi = ("Réussi" in decision_prof) or ("Validé" in decision_prof)

        if est_rate:
            pdf.set_fill_color(255, 235, 238)
            pdf.set_text_color(183, 28, 28)
            pdf.set_font("Helvetica", "B", 10)
            pdf.cell(0, 7, nettoyer_pdf("  RESULTAT DE L'EPREUVE CERTIFICATIVE : RATE (ECHEC UAA5)"), border=1, ln=True, fill=True)

            # Récupérer la justification (soit dans Statut, soit dans Anomalies si échec LMRA)
            motif_final = justificatif_prof
            if not motif_final and "Échec sécurité LMRA" in str(ot.get("Anomalies", "")):
                motif_final = str(ot.get("Anomalies", "")).replace("Échec sécurité LMRA :", "").strip()
            if not motif_final:
                motif_final = "Non-respect des exigences techniques ou de securite UAA5."

            pdf.set_text_color(30, 30, 30)
            pdf.set_font("Helvetica", "B", 8.8)
            pdf.multi_cell(0, 5, nettoyer_pdf(f"Justification de l'echec : {motif_final}"), border=1)
        elif est_reussi:
            pdf.set_fill_color(232, 245, 233)
            pdf.set_text_color(27, 94, 32)
            pdf.set_font("Helvetica", "B", 10)
            pdf.cell(0, 7, nettoyer_pdf("  RESULTAT DE L'EPREUVE CERTIFICATIVE : REUSSI (UAA5 VALIDEE)"), border=1, ln=True, fill=True)
            if justificatif_prof:
                pdf.set_text_color(30, 30, 30)
                pdf.set_font("Helvetica", "", 8.8)
                pdf.multi_cell(0, 5, nettoyer_pdf(f"Observations du professeur : {justificatif_prof}"), border=1)
        else:
            pdf.set_fill_color(255, 248, 225)
            pdf.set_text_color(130, 90, 0)
            pdf.set_font("Helvetica", "B", 9.5)
            pdf.cell(0, 7, nettoyer_pdf("  RESULTAT DE L'EPREUVE CERTIFICATIVE : EN ATTENTE DE VALIDATION PROFESSEUR"), border=1, ln=True, fill=True)

        pdf.ln(3)
    else:
        if justificatif_prof:
            pdf.set_text_color(30, 30, 30)
            pdf.set_font("Helvetica", "", 8.8)
            pdf.multi_cell(0, 5, nettoyer_pdf(f"Remarque du professeur : {justificatif_prof}"), border=1)
            pdf.ln(2.5)

    # --- SIGNATURES (ÉLÈVE & PROFESSEUR) ---
    pdf.set_text_color(20, 20, 20)
    pdf.set_font("Helvetica", "B", 8.8)
    y_sig = pdf.get_y()
    pdf.rect(10, y_sig, 90, 22)
    pdf.rect(110, y_sig, 90, 22)

    pdf.set_xy(12, y_sig + 1.5)
    pdf.cell(86, 4.5, nettoyer_pdf(f"Signature de l'eleve ({nom_complet}) :"))
    pdf.set_xy(112, y_sig + 1.5)
    pdf.cell(86, 4.5, nettoyer_pdf("Signature Professeur (Mr PIRET) - Visa UAA5 :"))

    return bytes(pdf.output())


# ==============================================================================
# CONNEXION GOOGLE SHEETS AVEC CACHE (ÉVITE LE DÉPASSEMENT DE QUOTA API)
# ==============================================================================
@st.cache_resource
def get_gspread_client():
    import gspread
    from google.oauth2.service_account import Credentials
    scopes = ["https://www.googleapis.com/auth/spreadsheets"]
    creds = Credentials.from_service_account_info(st.secrets["gsheets"], scopes=scopes)
    return gspread.authorize(creds)


def get_gsheet():
    client = get_gspread_client()
    return client.open_by_key(SPREADSHEET_ID).sheet1


def get_lmra_sheet():
    """Récupère ou crée automatiquement l'onglet de contrôle préalable LMRA."""
    import gspread
    client = get_gspread_client()
    spreadsheet = client.open_by_key(SPREADSHEET_ID)
    try:
        ws = spreadsheet.worksheet("Validation_LMRA")
    except gspread.WorksheetNotFound:
        ws = spreadsheet.add_worksheet(title="Validation_LMRA", rows=300, cols=7)
        ws.update("A1:G1", [COLONNES_LMRA_SESSIONS])
    return ws


@st.cache_data(ttl=20, show_spinner=False)
def charger_donnees_cache():
    """Lit les OT depuis Google Sheets avec cache de 20s pour préserver le quota API."""
    sheet = get_gsheet()
    all_rows = sheet.get_all_values()
    if not all_rows or all_rows[0] != COLONNES_SHEET:
        sheet.update("A1:P1", [COLONNES_SHEET])
    records = []
    for row in all_rows[1:]:
        if any(cell.strip() for cell in row):
            padded = row + [""] * (len(COLONNES_SHEET) - len(row))
            records.append(dict(zip(COLONNES_SHEET, padded[:len(COLONNES_SHEET)])))
    return records


def charger_donnees():
    """Charge toutes les lignes non vides depuis Google Sheets ou mémoire locale."""
    if "gsheets" in st.secrets:
        try:
            return charger_donnees_cache(), True
        except Exception as e:
            st.sidebar.warning(f"Mode hors-ligne actif (Quota/Erreur Sheets : {e})")

    if "ordres_travail" not in st.session_state:
        st.session_state.ordres_travail = []
    return st.session_state.ordres_travail, False


def enregistrer_ot(nouvel_ot, connecte_gsheet):
    """Écrit le nouvel OT sur la prochaine ligne libre A:P."""
    if connecte_gsheet:
        sheet = get_gsheet()
        all_rows = sheet.get_all_values()
        next_row = len(all_rows) + 1
        ligne = [str(nouvel_ot.get(col, "")) for col in COLONNES_SHEET]
        sheet.update(f"A{next_row}:P{next_row}", [ligne])
        st.cache_data.clear()
    else:
        st.session_state.ordres_travail.append(nouvel_ot)


def evaluer_ot_final_gsheet(id_ot, reussi, commentaire_prof, connecte_gsheet):
    """Enregistre la décision finale (Réussi ou Raté + justification) sur la ligne de l'OT."""
    comm = commentaire_prof.strip()
    if reussi:
        nouveau_statut = f"🟢 Réussi (Validé par Prof) | Obs : {comm}" if comm else "🟢 Réussi (Validé par Prof)"
    else:
        nouveau_statut = f"🔴 Raté (Échec UAA5) | Motif : {comm}" if comm else "🔴 Raté (Échec UAA5)"

    if connecte_gsheet:
        sheet = get_gsheet()
        all_rows = sheet.get_all_values()
        col_statut = COLONNES_SHEET.index("Statut") + 1
        for idx, row in enumerate(all_rows):
            if idx > 0 and len(row) > 0 and row[0].strip() == id_ot:
                sheet.update_cell(idx + 1, col_statut, nouveau_statut)
                break
        st.cache_data.clear()
    else:
        for ot in st.session_state.ordres_travail:
            if ot["ID_OT"] == id_ot:
                ot["Statut"] = nouveau_statut


# --- GESTION DES SOUMISSIONS LMRA AVANT DÉMARRAGE (AVEC CACHE) ---
@st.cache_data(ttl=15, show_spinner=False)
def lire_toutes_sessions_lmra_cache():
    ws = get_lmra_sheet()
    all_rows = ws.get_all_values()
    if not all_rows or all_rows[0] != COLONNES_LMRA_SESSIONS:
        ws.update("A1:G1", [COLONNES_LMRA_SESSIONS])
    return all_rows


def soumettre_lmra_prof(email_eleve, classe, cadre, resume_lmra, connecte_gsheet):
    """Envoie la LMRA complète au professeur pour validation avant UAA5."""
    email_clean = email_eleve.strip().lower()
    if connecte_gsheet:
        ws = get_lmra_sheet()
        all_rows = ws.get_all_values()
        if not all_rows or all_rows[0] != COLONNES_LMRA_SESSIONS:
            ws.update("A1:G1", [COLONNES_LMRA_SESSIONS])
            all_rows = [COLONNES_LMRA_SESSIONS]
        for idx, row in enumerate(all_rows[1:], start=2):
            if len(row) >= 6 and row[1].strip().lower() == email_clean and row[5] == "⏳ En attente validation LMRA":
                ws.update(f"A{idx}:G{idx}", [[
                    datetime.now().strftime("%Y-%m-%d %H:%M"),
                    email_clean, classe, cadre, resume_lmra,
                    "⏳ En attente validation LMRA", ""
                ]])
                st.cache_data.clear()
                return
        next_row = len(all_rows) + 1
        ws.update(f"A{next_row}:G{next_row}", [[
            datetime.now().strftime("%Y-%m-%d %H:%M"),
            email_clean, classe, cadre, resume_lmra,
            "⏳ En attente validation LMRA", ""
        ]])
        st.cache_data.clear()
    else:
        if "sessions_lmra" not in st.session_state:
            st.session_state.sessions_lmra = []
        st.session_state.sessions_lmra.append({
            "Date_Soumission": datetime.now().strftime("%Y-%m-%d %H:%M"),
            "Email_Eleve": email_clean,
            "Classe": classe,
            "Cadre": cadre,
            "Resume_LMRA": resume_lmra,
            "Statut_LMRA": "⏳ En attente validation LMRA",
            "Motif_Refus": ""
        })


def lire_session_lmra_eleve(email_eleve, connecte_gsheet):
    """Récupère l'état de la dernière LMRA soumise par l'élève."""
    if not email_eleve or "@" not in email_eleve:
        return None
    email_clean = email_eleve.strip().lower()
    if connecte_gsheet:
        try:
            all_rows = lire_toutes_sessions_lmra_cache()
            for row in reversed(all_rows[1:]):
                if len(row) >= 6 and row[1].strip().lower() == email_clean:
                    if row[5] in ["⏳ En attente validation LMRA", "🟢 LMRA Validée", "🔴 Échec UAA5 (LMRA refusée)"]:
                        return {
                            "Date_Soumission": row[0],
                            "Email_Eleve": row[1],
                            "Classe": row[2],
                            "Cadre": row[3],
                            "Resume_LMRA": row[4],
                            "Statut_LMRA": row[5],
                            "Motif_Refus": row[6] if len(row) >= 7 else ""
                        }
        except Exception:
            return None
    else:
        for s in reversed(st.session_state.get("sessions_lmra", [])):
            if s["Email_Eleve"] == email_clean and s["Statut_LMRA"] != "✔️ Clôturée":
                return s
    return None


def lister_lmra_en_attente(connecte_gsheet):
    """Liste toutes les LMRA en attente de décision professeur."""
    if connecte_gsheet:
        try:
            all_rows = lire_toutes_sessions_lmra_cache()
            res = []
            for idx, row in enumerate(all_rows[1:], start=2):
                if len(row) >= 6 and row[5] == "⏳ En attente validation LMRA":
                    res.append({
                        "row_idx": idx,
                        "Date_Soumission": row[0],
                        "Email_Eleve": row[1],
                        "Classe": row[2],
                        "Cadre": row[3],
                        "Resume_LMRA": row[4]
                    })
            return res
        except Exception:
            return []
    return [s for s in st.session_state.get("sessions_lmra", []) if s["Statut_LMRA"] == "⏳ En attente validation LMRA"]


def decider_lmra_prof(item_lmra, decision, motif_refus, connecte_gsheet):
    """Valide ou refuse (Échec UAA5) la LMRA de l'élève."""
    if connecte_gsheet:
        ws = get_lmra_sheet()
        ws.update(f"F{item_lmra['row_idx']}:G{item_lmra['row_idx']}", [[decision, motif_refus]])
        st.cache_data.clear()
    else:
        for s in st.session_state.get("sessions_lmra", []):
            if s["Email_Eleve"] == item_lmra["Email_Eleve"] and s["Statut_LMRA"] == "⏳ En attente validation LMRA":
                s["Statut_LMRA"] = decision
                s["Motif_Refus"] = motif_refus

    if "Échec" in decision:
        st.cache_data.clear()
        donnees_fraiches, _ = charger_donnees()
        numeros_existants = []
        for x in donnees_fraiches:
            parts = str(x.get("ID_OT", "")).split("-")
            if len(parts) == 3 and parts[2].isdigit():
                numeros_existants.append(int(parts[2]))
        prochain_num = (max(numeros_existants) + 1) if numeros_existants else 1
        nouvel_id = f"OT-2026-{prochain_num:03d}"
        maintenant_str = datetime.now().strftime("%Y-%m-%d %H:%M")
        motif_clean = motif_refus.strip() if motif_refus else "Piège(s) de sécurité non détecté(s) lors de la LMRA"

        ot_echec = {
            "ID_OT": nouvel_id,
            "Date_Debut": item_lmra.get("Date_Soumission", maintenant_str),
            "Date_Fin": maintenant_str,
            "Cadre": item_lmra.get("Cadre", "Certificatif"),
            "Email_Eleve": item_lmra["Email_Eleve"],
            "Classe": item_lmra.get("Classe", "6TQ"),
            "Machine": MACHINE_UAA5,
            "Type": "Maintenance Préventive (Bloqué LMRA)",
            "LMRA": item_lmra.get("Resume_LMRA", ""),
            "Mesures_Elec": "Intervention non autorisée (Échec étape sécurité LMRA)",
            "Mesures_Pneu": "N/A",
            "Compteur_h": "N/A",
            "Anomalies": f"Échec sécurité LMRA : {motif_clean}",
            "Correction_Effectuee": "Aucune - Accès machine refusé par le professeur",
            "Etat_Machine": "🔴 Intervention non démarrée (Échec LMRA)",
            "Statut": f"🔴 Raté (Échec LMRA) | Motif : {motif_clean}"
        }
        enregistrer_ot(ot_echec, connecte_gsheet)


def cloturer_session_lmra(email_eleve, connecte_gsheet):
    """Marque la session LMRA comme clôturée après enregistrement de l'OT final."""
    email_clean = email_eleve.strip().lower()
    if connecte_gsheet:
        try:
            ws = get_lmra_sheet()
            all_rows = ws.get_all_values()
            for idx, row in enumerate(all_rows[1:], start=2):
                if len(row) >= 6 and row[1].strip().lower() == email_clean and row[5] in ["🟢 LMRA Validée", "🔴 Échec UAA5 (LMRA refusée)"]:
                    ws.update_cell(idx, 6, "✔️ Clôturée")
            st.cache_data.clear()
        except Exception:
            pass
    else:
        for s in st.session_state.get("sessions_lmra", []):
            if s["Email_Eleve"] == email_clean and s["Statut_LMRA"] != "✔️ Clôturée":
                s["Statut_LMRA"] = "✔️ Clôturée"


ordres_travail, mode_gsheet = charger_donnees()

# Détermination dynamique de l'état actuel de la machine selon le dernier OT
etat_actuel_machine = "🟢 Opérationnel"
if ordres_travail:
    dernier_etat = str(ordres_travail[-1].get("Etat_Machine", ""))
    if "Hors service" in dernier_etat:
        etat_actuel_machine = "🔴 Hors service / Consigné"
    elif "réserve" in dernier_etat:
        etat_actuel_machine = "🟠 Opérationnel (Réserve)"
    else:
        etat_actuel_machine = "🟢 Opérationnel"

# ==============================================================================
# BARRE LATÉRALE : NAVIGATION & ÉTAT DU PARC
# ==============================================================================
with st.sidebar:
    st.title("⚙️ GMAO ATELIER EMI")
    st.caption("Option EMI • Collège Notre-Dame Dinant • Mr PIRET")
    if mode_gsheet:
        st.success("🟢 Base Google Sheets connectée")
    else:
        st.info("🟡 Mode démonstration (Mémoire locale)")

    if st.session_state["gmao_eleve_email"] and "@" in st.session_state["gmao_eleve_email"]:
        p_sb, n_sb = extraire_identite_email(st.session_state["gmao_eleve_email"])
        st.info(f"👤 Élève connecté :\n**{p_sb} {n_sb}** ({st.session_state['gmao_eleve_classe']})")

    st.divider()

    menu = st.radio(
        "Navigation",
        [
            "📊 Tableau de bord & Rapports PDF",
            "🛠️ Maintenance Préventive (UAA5)",
            "🚨 Maintenance Curative (À venir)",
            "🔌 Réalisation & Câblage (À venir)",
            "🔐 Validation Professeur"
        ]
    )

    st.divider()
    st.subheader("Équipement UAA5")
    st.markdown("**UAA5-CANARDS-01** : Course de canards")
    st.markdown(f"État actuel : **{etat_actuel_machine}**")

# ==============================================================================
# VUE 1 : TABLEAU DE BORD & CONSULTATION / EXPORT PDF DES OT
# ==============================================================================
if menu == "📊 Tableau de bord & Rapports PDF":
    head_l, head_r1 = st.columns([5, 1])
    head_l.header("Tableau de bord de maintenance — Course de canards")
    if head_r1.button("🔄 Actualiser", use_container_width=True):
        st.cache_data.clear()
        st.rerun()

    nb_total = len(ordres_travail)
    nb_attente = sum(1 for x in ordres_travail if "attente" in str(x.get("Statut", "")))
    nb_valides = sum(1 for x in ordres_travail if ("Validé" in str(x.get("Statut", "")) or "Réussi" in str(x.get("Statut", ""))))
    nb_echecs = sum(1 for x in ordres_travail if ("Échec" in str(x.get("Statut", "")) or "Raté" in str(x.get("Statut", ""))))

    c1, c2, c3, c4 = st.columns(4)
    c1.metric("Ordres de Travail (Total)", nb_total)
    c2.metric("En attente validation prof", nb_attente)
    c3.metric("OT Réussis / Validés", nb_valides)
    c4.metric("Échecs / Ratés (UAA5)", nb_echecs)

    st.divider()

    if not ordres_travail:
        st.info("Aucun Ordre de Travail enregistré pour le moment.")
    else:
        st.subheader("📄 Consulter ou imprimer une fiche d'intervention (Dossier UAA5)")

        options_ot = []
        for ot in ordres_travail:
            p, n = extraire_identite_email(ot.get("Email_Eleve", ""))
            identite = f"{p} {n}".strip() if n else ot.get("Email_Eleve", "Inconnu")
            dec_court, _ = parser_statut_prof(ot.get("Statut", ""))
            options_ot.append(f"{ot.get('ID_OT', '')} — {identite} ({ot.get('Cadre', '')}) • {ot.get('Date_Debut', '')} [{dec_court}]")

        choix_index = st.selectbox(
            "Sélectionnez l'intervention à afficher :",
            range(len(options_ot)),
            index=len(options_ot) - 1,
            format_func=lambda i: options_ot[i]
        )
        ot_sel = ordres_travail[choix_index]
        prenom_sel, nom_sel = extraire_identite_email(ot_sel.get("Email_Eleve", ""))
        dec_sel, justif_sel = parser_statut_prof(ot_sel.get("Statut", ""))

        with st.container(border=True):
            top_l, top_r = st.columns([3, 1])
            with top_l:
                st.markdown(f"### {ot_sel.get('ID_OT', '')} • {prenom_sel} {nom_sel} ({ot_sel.get('Classe', '')})")
                st.markdown(
                    f"**E-mail :** `{ot_sel.get('Email_Eleve', '')}`  |  "
                    f"**Cadre :** `{ot_sel.get('Cadre', '')}`  |  "
                    f"**Début :** {ot_sel.get('Date_Debut', '')}  |  "
                    f"**Fin :** {ot_sel.get('Date_Fin', '')}"
                )
            with top_r:
                pdf_bytes = generer_pdf_ot(ot_sel)
                suffixe_nom = f"{nom_sel}_{prenom_sel}" if nom_sel else "eleve"
                nom_fichier = f"{ot_sel.get('ID_OT', 'OT')}_{suffixe_nom}.pdf".replace(" ", "_")
                st.download_button(
                    label="📄 Télécharger PDF (UAA5)",
                    data=pdf_bytes,
                    file_name=nom_fichier,
                    mime="application/pdf",
                    type="primary",
                    use_container_width=True
                )

            if str(ot_sel.get("Cadre", "")).lower() == "certificatif":
                if "Raté" in dec_sel or "Échec" in dec_sel:
                    st.error(f"🛑 **ÉPREUVE CERTIFICATIVE : RATÉE** — {justif_sel if justif_sel else 'Échec UAA5'}")
                elif "Réussi" in dec_sel or "Validé" in dec_sel:
                    st.success(f"🎓 **ÉPREUVE CERTIFICATIVE : RÉUSSIE** {('— ' + justif_sel) if justif_sel else ''}")
                else:
                    st.info("⏳ **ÉPREUVE CERTIFICATIVE :** En attente d'évaluation par Mr Piret.")

            st.markdown("**🛡️ LMRA VOLTA :**")
            afficher_resume_lmra_detaille(ot_sel.get("LMRA", "Non renseignée"))
            st.divider()

            col_m1, col_m2 = st.columns(2)
            with col_m1:
                st.markdown("**⚡ Relevés Électriques, Thermiques & HMI**")
                st.info(ot_sel.get("Mesures_Elec", "N/A"))
            with col_m2:
                st.markdown("**💨 Relevés Pneumatiques, Méca & Compteur**")
                st.info(f"{ot_sel.get('Mesures_Pneu', 'N/A')}  |  **Compteur :** {ot_sel.get('Compteur_h', 'N/A')}")

            col_d1, col_d2 = st.columns(2)
            with col_d1:
                st.markdown("**🔍 Anomalie(s) constatée(s)**")
                anom = str(ot_sel.get("Anomalies", "RAS"))
                if anom == "RAS":
                    st.success("RAS (Aucune anomalie détectée)")
                else:
                    for a_item in anom.split(" | "):
                        st.warning(a_item)
            with col_d2:
                st.markdown("**🔧 Action corrective réalisée sur place**")
                st.write(ot_sel.get("Correction_Effectuee", "Aucune"))

            st.markdown(f"**État final de la machine :** {ot_sel.get('Etat_Machine', 'N/A')}   •   **Décision :** {dec_sel}")

        st.divider()

        st.subheader("📋 Liste synthétique des interventions")
        df_complet = pd.DataFrame(ordres_travail)
        cols_compactes = [c for c in ["ID_OT", "Date_Debut", "Date_Fin", "Email_Eleve", "Classe", "Cadre", "Statut"] if c in df_complet.columns]
        st.dataframe(df_complet[cols_compactes], use_container_width=True, hide_index=True)

# ==============================================================================
# VUE 2 : MAINTENANCE PRÉVENTIVE (LMRA VOLTA + VALIDATION PROF + FICHE UAA5)
# ==============================================================================
elif menu == "🛠️ Maintenance Préventive (UAA5)":
    st.header("Fiche d'Activité : Maintenance Préventive (UAA5)")
    st.caption("Option EMI — Collège Notre-Dame Dinant — Mr PIRET")

    if "heure_debut_ot" not in st.session_state:
        st.session_state.heure_debut_ot = datetime.now().time().replace(second=0, microsecond=0)

    # --- EN-TÊTE IDENTIFICATION ---
    with st.container(border=True):
        st.subheader("Identification de l'Ordre de Travail")
        col_a, col_b, col_c = st.columns([2, 1, 1.5])
        email_eleve = col_a.text_input(
            "E-mail Chromebook (prenom.nom@...)",
            value=st.session_state["gmao_eleve_email"],
            placeholder="martin.dupont@ecole.be",
            key="input_gmao_email",
            on_change=sync_gmao_email
        )
        classe = col_b.selectbox(
            "Classe",
            CLASSES_DISPO,
            index=CLASSES_DISPO.index(st.session_state["gmao_eleve_classe"]),
            key="input_gmao_classe",
            on_change=sync_gmao_classe
        )
        cadre = col_c.selectbox("Cadre pédagogique", ["Formatif", "Certificatif"])

        if email_eleve and "@" in email_eleve:
            p_prev, n_prev = extraire_identite_email(email_eleve)
            if n_prev:
                st.caption(f"👤 Élève identifié pour le rapport PDF : **{p_prev} {n_prev}**")

        col_d, col_e, col_f = st.columns([2.5, 1, 1])
        machine = col_d.selectbox("Équipement / Machine contrôlée", [MACHINE_UAA5])
        compteur_h = col_e.text_input("Compteur horaire (h)", placeholder="Ex: 1450")
        heure_debut_saisie = col_f.time_input("Heure de début", value=st.session_state.heure_debut_ot)

    session_lmra = lire_session_lmra_eleve(email_eleve, mode_gsheet)
    statut_lmra_actuel = session_lmra["Statut_LMRA"] if session_lmra else None

    # --- CAS D'ÉCHEC UAA5 PRONONCÉ PAR LE PROFESSEUR ---
    if statut_lmra_actuel == "🔴 Échec UAA5 (LMRA refusée)":
        st.error("🛑 **ÉCHEC UAA5 — ACCÈS À L'INTERVENTION REFUSÉ PAR LE PROFESSEUR**")
        st.warning(f"**Motif relevé par Mr Piret :** {session_lmra.get('Motif_Refus', 'Piège(s) de sécurité non détecté(s) lors de la LMRA.')}")
        st.info("Votre échec a été consigné dans le registre GMAO. Vous pouvez télécharger votre fiche récapitulative dans l'onglet **Tableau de bord & Rapports PDF**.")
        if st.button("🔄 Réinitialiser pour une nouvelle tentative (Formatif uniquement)"):
            cloturer_session_lmra(email_eleve, mode_gsheet)
            st.rerun()
        st.stop()

    # ==========================================================================
    # ÉTAPE PRÉALABLE OBLIGATOIRE : LMRA (A, B ET C SUR LE MÊME MODÈLE VERTICAL)
    # ==========================================================================
    lmra_deja_validee = (statut_lmra_actuel == "🟢 LMRA Validée")

    with st.container(border=True):
        st.subheader("🛡️ Étape 1 obligatoire : LMRA — Analyse des Risques de Dernière Minute (VOLTA)")
        if lmra_deja_validee:
            st.success("✅ **LMRA VALIDÉE PAR MR PIRET** — Vous êtes autorisé à réaliser la maintenance préventive ci-dessous.")
            afficher_resume_lmra_detaille(session_lmra.get("Resume_LMRA", ""))
        else:
            st.caption("Inspectez attentivement le poste. Pour chaque question, répondez OUI ou NON. Si vous répondez « NON » dans A ou B, ou « OUI » dans C, justifiez obligatoirement ci-dessous avant de soumettre à Mr Piret.")

            justifications_lmra_a = []
            justifications_lmra_b = []
            justifications_lmra_c = []

            def question_lmra_verticale(label, key, valeur_qui_declenche, liste_justif):
                c_q, c_r = st.columns([3.8, 1.2])
                c_q.markdown(label)
                rep = c_r.radio(
                    label,
                    ["OUI", "NON"],
                    index=None,
                    horizontal=True,
                    label_visibility="collapsed",
                    key=key
                )
                if rep is None:
                    return False
                if rep == valeur_qui_declenche:
                    justif = st.text_input(
                        f"⚠️ Justification obligatoire ({rep}) — « {label.replace(' ?', '')} » :",
                        placeholder="Décrivez précisément le piège/risque constaté ou la mesure prise...",
                        key=f"justif_{key}"
                    )
                    if not justif.strip():
                        return False
                    liste_justif.append(f"{label.replace(' ?', '')} [{rep}] : {justif.strip()}")
                return True

            # --- GROUPE A ---
            st.markdown("#### A. Connaissances / Informations")
            st.caption("Attendu : OUI. Si vous laissez NON, justifiez ci-dessous.")
            questions_a = [
                ("Je connais ma tâche ?", "lmra_a1"),
                ("Je sais quels EPI je dois porter ?", "lmra_a2"),
                ("Je connais le contenu des instructions de travail / de la TRA / du permis de travail ?", "lmra_a3"),
                ("Connaît-on l'endroit où je travaille ?", "lmra_a4"),
                ("Je sais où se trouvent les douches d'urgence, les extincteurs, les lieux de rassemblement et le chemin d'évacuation ?", "lmra_a5")
            ]
            a_valide = all(
                question_lmra_verticale(q, k, "NON", justifications_lmra_a)
                for q, k in questions_a
            )

            st.markdown("---")
            # --- GROUPE B ---
            st.markdown("#### B. Conditions pour un travail en toute sécurité")
            st.caption("Attendu : OUI. Si vous laissez NON (piège détecté), justifiez ci-dessous.")
            questions_b = [
                ("Mon lieu de travail est-il rangé ?", "lmra_b1"),
                ("Mes EPI offrent-ils une protection suffisante ?", "lmra_b2"),
                ("Les conditions climatiques sont-elles adaptées ?", "lmra_b3"),
                ("Je dispose des bons équipements de travail ?", "lmra_b4"),
                ("Mon outil est-il en bon état ?", "lmra_b5"),
                ("Mon lieu de travail est-il suffisamment éclairé ?", "lmra_b6"),
                ("La partie de l'installation est-elle sécurisée ?", "lmra_b7"),
                ("Ma zone de travail est-elle délimitée ?", "lmra_b8")
            ]
            b_valide = all(
                question_lmra_verticale(q, k, "NON", justifications_lmra_b)
                for q, k in questions_b
            )

            st.markdown("---")
            # --- GROUPE C ---
            st.markdown("#### C. Risques présents pendant les travaux")
            st.caption("Attendu : NON. Si vous cochez OUI (risque présent), justifiez la mesure prise pour le supprimer ou le limiter.")
            questions_c = [
                ("Existe-t-il un danger de trébuchement ?", "lmra_c1"),
                ("Y a-t-il un danger de chute d'objet ?", "lmra_c2"),
                ("Y a-t-il un danger de chute en cas de travail en hauteur ?", "lmra_c3"),
                ("Y a-t-il un risque d'électrocution ?", "lmra_c4"),
                ("Y a-t-il un risque d'explosion ?", "lmra_c5"),
                ("Une exposition à des substances dangereuses est-elle possible ?", "lmra_c6"),
                ("Est-il possible de se faire mal et/ou de se cogner ?", "lmra_c7"),
                ("Y a-t-il un danger pour l'environnement ?", "lmra_c8")
            ]
            c_valide = all(
                question_lmra_verticale(q, k, "OUI", justifications_lmra_c)
                for q, k in questions_c
            )

            lmra_saisie_complete = a_valide and b_valide and c_valide

            st.markdown("---")
            col_sub1, col_sub2 = st.columns([2, 1])
            with col_sub1:
                if st.button("📤 Soumettre la LMRA à Mr Piret pour validation", type="primary", use_container_width=True, disabled=not lmra_saisie_complete):
                    if not email_eleve or "@" not in email_eleve:
                        st.warning("Veuillez d'abord saisir votre adresse e-mail scolaire en haut de la fiche.")
                    else:
                        morceaux_lmra = []
                        if justifications_lmra_a:
                            morceaux_lmra.append("Groupe A (NON justifié) -> " + " ; ".join(justifications_lmra_a))
                        else:
                            morceaux_lmra.append("Groupe A : Tous OUI")

                        if justifications_lmra_b:
                            morceaux_lmra.append("Groupe B (NON justifié) -> " + " ; ".join(justifications_lmra_b))
                        else:
                            morceaux_lmra.append("Groupe B : Tous OUI")

                        if justifications_lmra_c:
                            morceaux_lmra.append("Groupe C (Risques OUI justifiés) -> " + " ; ".join(justifications_lmra_c))
                        else:
                            morceaux_lmra.append("Groupe C : Tous NON")

                        resume_complet = " | ".join(morceaux_lmra)
                        soumettre_lmra_prof(email_eleve, classe, cadre, resume_complet, mode_gsheet)
                        st.rerun()

            with col_sub2:
                if st.button("🔄 Vérifier la décision de Mr Piret", use_container_width=True):
                    st.cache_data.clear()
                    st.rerun()

            if not lmra_saisie_complete:
                st.info("ℹ️ Répondez à toutes les questions A, B et C et complétez les justifications demandées pour activer le bouton d'envoi à Mr Piret.")

            if statut_lmra_actuel == "⏳ En attente validation LMRA":
                st.warning("⏳ **Votre LMRA a été transmise à Mr Piret.** Attendez qu'il vérifie votre analyse de risques puis cliquez sur **« 🔄 Vérifier la décision de Mr Piret »**.")

    # ==========================================================================
    # VERROU DE SÉCURITÉ : ACCÈS À L'UAA5 UNIQUEMENT SI LMRA VALIDÉE PAR LE PROF
    # ==========================================================================
    if not lmra_deja_validee:
        st.error("🛑 **GAMME DE MAINTENANCE VERROUILLÉE** — Vous ne pouvez pas démarrer l'intervention sur la Course de canards tant que Mr Piret n'a pas validé votre LMRA.")
        st.stop()

    # ==========================================================================
    # ÉTAPE 2 : GAMME STRUCTURÉE EN 2 PHASES (SOUS TENSION vs HORS TENSION)
    # ==========================================================================
    st.subheader("📋 Étape 2 : Gamme de maintenance préventive (Organisation Sous Tension / Hors Tension)")
    st.info("💡 **Méthode de travail UAA5 :** Réalisez d'abord tous les contrôles fonctionnels et mesures **SOUS TENSION (Phase A)**, puis consignez l'installation (8 Règles d'Or + VAT) pour effectuer les opérations internes **HORS TENSION (Phase B)**. Aucune case n'est pré-cochée : vous voyez exactement ce qu'il reste à contrôler.")

    anomalies_detectees = []
    points_non_coches = []
    justifs_anomalies_manquantes = []
    total_points_gamme = 0
    points_completes = 0

    def ligne_gamme(categorie, label, key):
        global total_points_gamme, points_completes
        total_points_gamme += 1

        c_stat, c_lbl, c_btn = st.columns([0.35, 3.15, 2.0])
        choix_actuel = st.session_state.get(key, None)
        if choix_actuel is None:
            c_stat.markdown("⬜")
        elif choix_actuel == "Conforme":
            c_stat.markdown("✅")
        elif choix_actuel == "Anomalie":
            c_stat.markdown("⚠️")
        else:
            c_stat.markdown("➖")

        c_lbl.markdown(f"**{label}**")
        choix = c_btn.radio(
            label,
            ["Conforme", "Anomalie", "N/A"],
            index=None,
            horizontal=True,
            label_visibility="collapsed",
            key=key
        )

        if choix is None:
            points_non_coches.append(f"[{categorie}] {label}")
        else:
            points_completes += 1
            if choix == "Anomalie":
                justif_pt = st.text_input(
                    f"⚠️ Justification obligatoire de l'anomalie — « {label} » :",
                    placeholder="Expliquez précisément ce qui est non conforme sur ce point...",
                    key=f"justif_pt_{key}"
                )
                if not justif_pt.strip():
                    justifs_anomalies_manquantes.append(f"[{categorie}] {label}")
                else:
                    anomalies_detectees.append(f"[{categorie}] {label} -> {justif_pt.strip()}")

        return choix

    # --- NAVIGATION PAR ONGLETS : PHASE A (SOUS TENSION) & PHASE B (HORS TENSION) ---
    tab_sous_tension, tab_hors_tension = st.tabs([
        "⚡ PHASE A : Opérations SOUS TENSION (Essais, Mesures, HMI, FRL, ARU)",
        "🔒 PHASE B : Opérations HORS TENSION (Après Consignation & VAT)"
    ])

    # ==========================================================================
    # PHASE A : SOUS TENSION
    # ==========================================================================
    with tab_sous_tension:
        st.warning("⚡ **INSTALLATION SOUS TENSION** — Portez vos EPI adaptés. Ne touchez à aucune partie nue sous tension.")

        with st.expander("A1. CONTRÔLES FONCTIONNELS, ÉLECTRIQUES & THERMIQUES (Sous tension)", expanded=True):
            for lbl, k in [
                ("Câbles et réseaux : vérifier l'état extérieur des câbles et relever les tensions", "st_elec_1"),
                ("Actionneurs et capteurs : tester les mouvements en mode MANU ou via HMI", "st_elec_2"),
                ("Mode Auto et diagnostic : vérifier le cycle Auto et relever les erreurs dans le HMI", "st_elec_3"),
                ("Armoire (façade & ventilation) : vérifier ventilateurs, filtres et voyants", "st_elec_4"),
                ("Température : contrôler l'absence d'échauffement anormal (coffret / moteurs)", "st_elec_6")
            ]:
                ligne_gamme("Sous tension - Élec/Auto", lbl, k)

            st.markdown("---")
            st.markdown("##### 📏 Relevés électriques et thermiques")
            m1, m2, m3, m4 = st.columns(4)
            u_l1l2 = m1.number_input("Tension L1-L2 (V)", value=400.0, step=0.5)
            u_l2l3 = m2.number_input("Tension L2-L3 (V)", value=400.0, step=0.5)
            u_l3l1 = m3.number_input("Tension L3-L1 (V)", value=400.0, step=0.5)
            u_24v = m4.number_input("Tension commande 24V DC (V)", value=24.0, step=0.1)

            t1, t2 = st.columns(2)
            t_thermostat = t1.number_input("Réglage thermostat armoire (°C)", value=35, step=1)
            t_armoire = t2.number_input("Température mesurée armoire (°C)", value=22, step=1)

            st.markdown("---")
            st.markdown("##### 🖥️ Relevé des erreurs et alarmes présentes dans le HMI (Pupitre)")
            aucun_defaut_hmi = st.checkbox("Aucun défaut actif ni historique d'erreur dans le HMI", value=False, key="chk_no_hmi")
            defauts_hmi_liste = st.text_area(
                "Listez ci-dessous toutes les erreurs / alarmes relevées dans le HMI (une erreur par ligne) :",
                placeholder="Ex:\n- Erreur E04 : Défaut capteur fin de course vérin 2\n- Alarme A12 : Seuil pression pneumatique bas\n- Défaut communication variateur...",
                height=115,
                disabled=aucun_defaut_hmi,
                key="txt_defauts_hmi"
            )

        with st.expander("A2. PNEUMATIQUE ET HYDRAULIQUE (Sous pression)", expanded=True):
            for lbl, k in [
                ("Étanchéité : vérifier l'absence de fuite sur les circuits pneumatiques et hydrauliques", "st_pneu_1"),
                ("Unité de conditionnement d'air (FRL) : niveau d'huile, état du filtre et condensats", "st_pneu_2"),
                ("Pression : vérifier et adapter selon les données techniques de la machine", "st_pneu_3")
            ]:
                ligne_gamme("Sous tension - Pneumatique", lbl, k)

            st.markdown("---")
            st.markdown("##### 📏 Relevés pneumatiques")
            p1, p2, p3 = st.columns(3)
            p_reseau = p1.number_input("Pression réseau (bar)", value=6.5, step=0.1)
            p_frl = p2.number_input("Pression régulée FRL (bar)", value=6.0, step=0.1)
            purge_ok = p3.selectbox("Purge des condensats effectuée ?", ["Oui", "Non", "N/A"])

        with st.expander("A3. ESSAIS DE SÉCURITÉ DYNAMIQUE (Sous tension)", expanded=True):
            for lbl, k in [
                ("Tester l'ARU (arrêt d'urgence) et l'interrupteur différentiel (bouton test)", "st_secu_2"),
                ("Éclairage de secours : contrôler le fonctionnement et la batterie", "st_secu_3")
            ]:
                ligne_gamme("Sous tension - Sécurité", lbl, k)

    # ==========================================================================
    # PHASE B : HORS TENSION (APRÈS CONSIGNATION)
    # ==========================================================================
    with tab_hors_tension:
        st.success("🔒 **INSTALLATION CONSIGNÉE HORS TENSION** — Appliquez les 8 Règles d'Or VOLTA (Séparation + Cadenas + VAT = 0 V) avant d'ouvrir l'armoire ou d'intervenir sur les organes.")

        with st.expander("B1. CONSIGNATION & MISE EN SÉCURITÉ ÉLECTRIQUE", expanded=True):
            for lbl, k in [
                ("Consignation / VAT : séparation, verrouillage cadenas et vérification d'absence de tension (0 V)", "ht_secu_1"),
                ("Thermostat d'armoire : vérifier le réglage interne (selon données techniques)", "ht_elec_5")
            ]:
                ligne_gamme("Hors tension - Consignation", lbl, k)

        with st.expander("B2. NETTOYAGE (Coffret, Actionneurs, Capteurs)", expanded=True):
            for lbl, k in [
                ("Ensemble : nettoyage du coffret électrique et de la machine", "ht_net_1"),
                ("Actionneurs (moteurs, vérins, distributeurs, etc.)", "ht_net_2"),
                ("Capteurs : nettoyage et contrôle alignement des têtes et réflecteurs", "ht_net_3")
            ]:
                ligne_gamme("Hors tension - Nettoyage", lbl, k)

        with st.expander("B3. MÉCANIQUE ET SERRAGE", expanded=True):
            for lbl, k in [
                ("Serrage (vis) : borniers, fixations, cosses (tournevis dynamométrique)", "ht_meca_1"),
                ("Vérification des bornes de la plaque à bornes MAT (moteur asynchrone)", "ht_meca_2"),
                ("Transmissions : état/tension courroies, chaînes, accouplements et roulements", "ht_meca_3")
            ]:
                ligne_gamme("Hors tension - Mécanique", lbl, k)

            obs_meca = st.text_input("Observations mécaniques / Couple de serrage", placeholder="Ex: Resserrage borniers à 2,5 Nm OK")

        with st.expander("B4. PROTECTIONS MÉCANIQUES & REMPLACEMENT PÉRIODIQUE", expanded=True):
            for lbl, k in [
                ("Protection mécanique : remise en place plastron, carters et capots", "ht_secu_4"),
                ("Remplacement périodique : changer des composants après X h d'utilisation", "ht_secu_5")
            ]:
                ligne_gamme("Hors tension - Protection/Remp.", lbl, k)

            pieces_remp = st.text_input("Composants remplacés (Réf + Qté)", placeholder="Ex: Aucune ou Filtre armoire (x1)")

    # ==========================================================================
    # TABLEAU DE BORD D'AVANCEMENT DE LA GAMME (SOUS & HORS TENSION)
    # ==========================================================================
    with st.container(border=True):
        st.markdown(f"#### 📊 Avancement des contrôles : **{points_completes} / {total_points_gamme}** points vérifiés")
        st.progress(points_completes / total_points_gamme if total_points_gamme else 0.0)

        if points_non_coches:
            with st.expander(f"⏳ Voir les {len(points_non_coches)} point(s) restant(s) à cocher (Sous ou Hors tension)", expanded=False):
                for p_rest in points_non_coches:
                    st.write(f"- ⬜ {p_rest}")

        if justifs_anomalies_manquantes:
            st.error(f"⚠️ **Justification manquante pour {len(justifs_anomalies_manquantes)} anomalie(s) cochée(s) :** {', '.join(justifs_anomalies_manquantes)}")

    # --- BILAN : ANOMALIES, CORRECTION & STATUT FINAL ---
    with st.container(border=True):
        st.subheader("📝 Étape 3 : Bilan d'intervention, Correction & Remise en service")

        if anomalies_detectees:
            st.warning(f"⚠️ **{len(anomalies_detectees)} anomalie(s) justifiée(s) dans la check-list :**")
            for a_det in anomalies_detectees:
                st.write(f"- {a_det}")

        col_anom, col_corr = st.columns(2)
        with col_anom:
            anomalies_txt = st.text_area(
                "1. SYNTHÈSE DES ANOMALIES / PIÈCES À COMMANDER",
                placeholder="Complétez si besoin avec les références de pièces à prévoir pour la suite."
            )
        with col_corr:
            correction_txt = st.text_area(
                "2. ACTION(S) CORRECTIVE(S) RÉALISÉE(S) SUR PLACE",
                placeholder="Ex: Nettoyage et réalignement du capteur S2 + réglage du régulateur FRL à 6,0 bar. Acquittement défauts HMI et essai fonctionnel OK."
            )

        options_etat = [
            "🟢 Opérationnel (Aucune anomalie)",
            "🟢 Opérationnel (Anomalie(s) détectée(s) et corrigée(s))",
            "🟠 Opérationnel avec réserve (Pièce à prévoir)",
            "🔴 Hors service / Consigné (Anomalie non résolue)"
        ]
        index_defaut = 1 if anomalies_detectees else 0
        etat_machine_final = st.selectbox(
            "3. STATUT FINAL DE L'ÉQUIPEMENT APRÈS INTERVENTION",
            options_etat,
            index=index_defaut
        )

        hmi_valide = aucun_defaut_hmi or bool(defauts_hmi_liste.strip())
        gamme_complete = (len(points_non_coches) == 0) and (len(justifs_anomalies_manquantes) == 0) and hmi_valide

        if not gamme_complete:
            manques = []
            if points_non_coches:
                manques.append(f"{len(points_non_coches)} point(s) de contrôle non coché(s)")
            if justifs_anomalies_manquantes:
                manques.append(f"{len(justifs_anomalies_manquantes)} justification(s) d'anomalie manquante(s)")
            if not hmi_valide:
                manques.append("relevé des erreurs HMI non complété (listez les erreurs ou cochez 'Aucun défaut')")
            st.info(f"ℹ️ Pour activer la clôture de l'intervention, complétez : **{', '.join(manques)}**.")

        if st.button("✅ Clôturer l'intervention et demander la validation finale", type="primary", use_container_width=True, disabled=not gamme_complete):
            if not email_eleve or "@" not in email_eleve:
                st.warning("Veuillez entrer votre adresse e-mail scolaire valide.")
            elif (anomalies_detectees or "corrigée" in etat_machine_final or "réserve" in etat_machine_final or "Hors service" in etat_machine_final) and not (anomalies_detectees or anomalies_txt.strip()):
                st.error("Veuillez décrire l'anomalie constatée dans la case 1.")
            elif ("corrigée" in etat_machine_final) and not correction_txt.strip():
                st.error("Vous avez indiqué que l'anomalie a été corrigée : décrivez obligatoirement l'action corrective effectuée dans la case 2.")
            else:
                st.cache_data.clear()
                donnees_fraiches, _ = charger_donnees()
                numeros_existants = []
                for x in donnees_fraiches:
                    parts = str(x.get("ID_OT", "")).split("-")
                    if len(parts) == 3 and parts[2].isdigit():
                        numeros_existants.append(int(parts[2]))
                prochain_num = (max(numeros_existants) + 1) if numeros_existants else 1
                nouvel_id = f"OT-2026-{prochain_num:03d}"

                maintenant = datetime.now()
                dt_debut_complet = datetime.combine(maintenant.date(), heure_debut_saisie)

                resume_lmra_final = f"Validée par Prof | {session_lmra.get('Resume_LMRA', '')}" if session_lmra else "Validée"

                liste_anom_pdf = list(anomalies_detectees)
                if anomalies_txt.strip():
                    liste_anom_pdf.append("Synthèse / Pièces à prévoir : " + anomalies_txt.strip())
                resume_anomalies = " | ".join(liste_anom_pdf) if liste_anom_pdf else "RAS"

                liste_corr_pdf = []
                if correction_txt.strip():
                    liste_corr_pdf.append(correction_txt.strip())
                if pieces_remp.strip():
                    liste_corr_pdf.append(f"Pièces remplacées : {pieces_remp.strip()}")
                resume_corrections = " | ".join(liste_corr_pdf) if liste_corr_pdf else "Aucune (RAS)"

                if aucun_defaut_hmi:
                    hmi_resume = "Aucun défaut actif ni historique"
                else:
                    lignes_hmi = [l.strip().lstrip("-").strip() for l in defauts_hmi_liste.splitlines() if l.strip()]
                    hmi_resume = " ; ".join(lignes_hmi)

                mesures_pneu_meca = f"Réseau:{p_reseau} bar | FRL:{p_frl} bar | Purge:{purge_ok}"
                if obs_meca.strip():
                    mesures_pneu_meca += f" | Méca : {obs_meca.strip()}"

                nouvel_ot = {
                    "ID_OT": nouvel_id,
                    "Date_Debut": dt_debut_complet.strftime("%Y-%m-%d %H:%M"),
                    "Date_Fin": maintenant.strftime("%Y-%m-%d %H:%M"),
                    "Cadre": cadre,
                    "Email_Eleve": email_eleve.strip().lower(),
                    "Classe": classe,
                    "Machine": machine,
                    "Type": "Maintenance Préventive",
                    "LMRA": resume_lmra_final,
                    "Mesures_Elec": f"L1-L2:{u_l1l2}V | L2-L3:{u_l2l3}V | L3-L1:{u_l3l1}V | 24V:{u_24v}V | T°:{t_armoire}°C (Th:{t_thermostat}°C) | Erreurs HMI : {hmi_resume}",
                    "Mesures_Pneu": mesures_pneu_meca,
                    "Compteur_h": f"{compteur_h} h" if compteur_h else "N/A",
                    "Anomalies": resume_anomalies,
                    "Correction_Effectuee": resume_corrections,
                    "Etat_Machine": etat_machine_final,
                    "Statut": "⏳ En attente validation prof"
                }
                enregistrer_ot(nouvel_ot, mode_gsheet)
                cloturer_session_lmra(email_eleve, mode_gsheet)
                st.session_state.heure_debut_ot = datetime.now().time().replace(second=0, microsecond=0)
                st.success(f"Rapport **{nouvel_id}** enregistré ({etat_machine_final}) ! Appelez Mr Piret pour la validation finale.")

# ==============================================================================
# VUES EN ATTENTE : CURATIF & RÉALISATION
# ==============================================================================
elif menu == "🚨 Maintenance Curative (À venir)":
    st.header("Maintenance Curative (Dépannage)")
    st.info("Ce module sera activé une fois la gamme préventive testée avec la classe.")

elif menu == "🔌 Réalisation & Câblage (À venir)":
    st.header("Réalisation / Conception / Montages éphémères")
    st.info("Ce module intégrera les codes exercices (EX/SA/TP), le câblage et le paramétrage variateur/API.")

# ==============================================================================
# VUE 5 : VALIDATION PROFESSEUR (CONTRÔLE LMRA DÉTAILLÉ + ÉVALUATION FINALE OT)
# ==============================================================================
elif menu == "🔐 Validation Professeur":
    st.header("Espace Professeur — Contrôle LMRA & Validation des rapports GMAO")
    pin = st.text_input("Code PIN Professeur", type="password")

    if pin == CODE_PIN_PROF:
        bar_l, bar_m, bar_r = st.columns([3, 1, 1])
        bar_l.success("Session professeur déverrouillée.")
        if bar_m.button("🔄 Actualiser", key="refresh_prof", use_container_width=True):
            st.cache_data.clear()
            st.rerun()
        bar_r.link_button("📊 Google Sheet", SHEET_URL, use_container_width=True)

        # --- ENCART AIDE-MÉMOIRE SIMPLIFIÉ DES 21 POINTS LMRA (VOLTA) ---
        with st.expander("📋 Grille de référence LMRA (Les 21 points A, B, C en bref — Aide-mémoire pièges)", expanded=False):
            g_col1, g_col2, g_col3 = st.columns(3)
            with g_col1:
                st.markdown("**A. Connaissances (Attendu : OUI)**")
                st.markdown("""
                1. Connaître sa tâche
                2. Savoir quels **EPI** porter
                3. Connaître **instructions / TRA / permis**
                4. Endroit de travail connu
                5. Connaître **douches, extincteurs, rassemblement, évacuation**
                """)
            with g_col2:
                st.markdown("**B. Conditions sécurité (Attendu : OUI)**")
                st.markdown("""
                1. Lieu de travail **rangé**
                2. **EPI** suffisants / en bon état
                3. Conditions climatiques adaptées
                4. **Bons équipements** de travail
                5. **Outil en bon état** (isolé/non abîmé)
                6. Lieu suffisamment **éclairé**
                7. Installation **sécurisée / consignée**
                8. Zone de travail **délimitée / balisée**
                """)
            with g_col3:
                st.markdown("**C. Risques présents (Attendu : NON)**")
                st.markdown("""
                1. Danger de **trébuchement** (câbles/objets au sol)
                2. Danger de **chute d'objet**
                3. Danger de **chute en hauteur**
                4. Risque d'**électrocution** (fil dénudé/coffret ouvert)
                5. Risque d'**explosion** (ATEX/solvants)
                6. **Substances dangereuses** (produits/étiquettes)
                7. Risque de **se faire mal / se cogner**
                8. Danger pour l'**environnement** (fuites/déchets)
                """)

        # --- ÉTAPE 1 : CONTRÔLE DES LMRA AVANT AUTORISATION UAA5 ---
        st.subheader("🛡️ 1. LMRA en attente de feu vert (Avant démarrage UAA5)")
        lmra_attente = lister_lmra_en_attente(mode_gsheet)
        if not lmra_attente:
            st.info("Aucune LMRA en attente de vérification.")
        else:
            for idx_l, item in enumerate(lmra_attente):
                p_l, n_l = extraire_identite_email(item["Email_Eleve"])
                with st.container(border=True):
                    st.markdown(f"### {p_l} {n_l} (`{item['Email_Eleve']}` — {item['Classe']}) • *{item['Cadre']}* • {item['Date_Soumission']}")
                    st.markdown("**Détail point par point de l'analyse LMRA soumise :**")
                    afficher_resume_lmra_detaille(item["Resume_LMRA"])

                    motif_refus = st.text_input(
                        "Motif en cas de refus / Échec UAA5 (obligatoire si refusé — figurera sur le PDF) :",
                        placeholder="Ex: Absence d'éclairage de sécurité et câble dénudé non repérés lors de la LMRA.",
                        key=f"refus_txt_{idx_l}_{item['Email_Eleve']}"
                    )
                    col_btn_ok, col_btn_ko = st.columns(2)
                    with col_btn_ok:
                        if st.button("🟢 Valider LMRA (Autoriser UAA5)", key=f"ok_lmra_{idx_l}_{item['Email_Eleve']}", type="primary", use_container_width=True):
                            decider_lmra_prof(item, "🟢 LMRA Validée", "", mode_gsheet)
                            st.toast(f"LMRA validée pour {p_l} {n_l} !")
                            st.rerun()
                    with col_btn_ko:
                        if st.button("🔴 Refuser LMRA (Échec UAA5)", key=f"ko_lmra_{idx_l}_{item['Email_Eleve']}", use_container_width=True):
                            if not motif_refus.strip():
                                st.error("Veuillez indiquer le motif de refus avant de prononcer l'échec.")
                            else:
                                decider_lmra_prof(item, "🔴 Échec UAA5 (LMRA refusée)", motif_refus.strip(), mode_gsheet)
                                st.toast(f"Échec UAA5 enregistré pour {p_l} {n_l}.")
                                st.rerun()

        st.divider()

        # --- ÉTAPE 2 : RAPPORTS D'INTERVENTION EN ATTENTE DE VALIDATION FINALE ---
        st.subheader("📋 2. Rapports GMAO en attente de validation finale (Réussi / Raté)")
        en_attente = [ot for ot in ordres_travail if "attente" in str(ot.get("Statut", ""))]

        if not en_attente:
            st.info("Aucun rapport en attente de validation.")
        else:
            for ot in en_attente:
                p_val, n_val = extraire_identite_email(ot.get("Email_Eleve", ""))
                est_certif = (str(ot.get("Cadre", "")).lower() == "certificatif")
                with st.container(border=True):
                    badge_cadre = "🎓 CERTIFICATIF" if est_certif else "📘 FORMATIF"
                    st.markdown(f"### {ot['ID_OT']} — {p_val} {n_val} ({badge_cadre})")
                    st.write(f"**E-mail :** {ot['Email_Eleve']} ({ot['Classe']}) | **Début :** {ot.get('Date_Debut', '')} | **Fin :** {ot.get('Date_Fin', '')}")
                    st.markdown("**LMRA VOLTA :**")
                    afficher_resume_lmra_detaille(ot.get("LMRA", "N/A"))
                    st.write(f"**Élec/Thermique/HMI :** {ot['Mesures_Elec']}")
                    st.write(f"**Pneumatique/Méca :** {ot['Mesures_Pneu']} | **Compteur :** {ot['Compteur_h']}")
                    st.markdown("**Anomalie(s) détectée(s) :**")
                    for a_line in str(ot.get("Anomalies", "RAS")).split(" | "):
                        st.write(f"- {a_line}")
                    st.write(f"**Action corrective réalisée :** {ot.get('Correction_Effectuee', 'Aucune')}")
                    st.write(f"**État final déclaré :** {ot.get('Etat_Machine', 'N/A')}")

                    st.divider()
                    justif_eval = st.text_input(
                        "Justificatif / Observations du professeur (obligatoire si Raté — figurera sur le PDF) :",
                        placeholder="Ex: Panne capteur S2 non diagnostiquée / Oubli de consignation avant ouverture coffret...",
                        key=f"justif_eval_{ot['ID_OT']}"
                    )

                    col_v_ok, col_v_ko = st.columns(2)
                    with col_v_ok:
                        if st.button("🟢 Réussi (Valider l'épreuve)", key=f"btn_ok_{ot['ID_OT']}", type="primary", use_container_width=True):
                            evaluer_ot_final_gsheet(ot["ID_OT"], True, justif_eval, mode_gsheet)
                            st.toast(f"Ordre de travail {ot['ID_OT']} marqué RÉUSSI !")
                            st.rerun()
                    with col_v_ko:
                        if st.button("🔴 Raté (Échec UAA5 + Justificatif)", key=f"btn_ko_{ot['ID_OT']}", use_container_width=True):
                            if not justif_eval.strip():
                                st.error("Veuillez saisir le justificatif de l'échec dans le champ ci-dessus avant de valider.")
                            else:
                                evaluer_ot_final_gsheet(ot["ID_OT"], False, justif_eval, mode_gsheet)
                                st.toast(f"Ordre de travail {ot['ID_OT']} marqué RATÉ.")
                                st.rerun()
    elif pin:
        st.error("Code PIN incorrect.")
