import json
import os
import tempfile
import uuid
from datetime import datetime

import pandas as pd
import streamlit as st
from oauth2client.service_account import ServiceAccountCredentials
from pydrive2.auth import GoogleAuth
from pydrive2.drive import GoogleDrive

# -----------------------------
# CONFIGURAÇÃO DO APP
# -----------------------------
st.set_page_config(page_title="Relatório de Turno", page_icon="🏭", layout="centered")
st.title("📋 Relatório de Turno — NOVA VERSÃO")
st.markdown("Preencha as informações e tire as fotos. As imagens serão enviadas automaticamente ao Google Drive.")

# -----------------------------
# CARREGAR CREDENCIAIS (st.secrets)
# -----------------------------
creds_dict = st.secrets.get("google")
PASTA_PRINCIPAL_ID = st.secrets["google"].get("drive_folder_id")

if not creds_dict:
    st.error("❗ Credenciais Google ausentes em st.secrets['google']")
    st.stop()
if not PASTA_PRINCIPAL_ID:
    st.error("❗ ID da pasta do Drive ausente em st.secrets['drive_folder_id']")
    st.stop()

# Autenticação Drive
SCOPES = ["https://www.googleapis.com/auth/drive"]
creds = ServiceAccountCredentials.from_json_keyfile_dict(creds_dict, scopes=SCOPES)
gauth = GoogleAuth()
gauth.credentials = creds
drive = GoogleDrive(gauth)

# -----------------------------
# ESTADO DA SESSÃO
# -----------------------------
ETAPAS = ["Floop", "Formação", "Serra", "Bisel", "Enfardadeira"]
if "fotos" not in st.session_state:
    st.session_state.fotos = {etapa: [] for etapa in ETAPAS}

# -----------------------------
# FORMULÁRIO PRINCIPAL
# -----------------------------
col1, col2 = st.columns(2)
with col1:
    data = st.date_input("Data *", datetime.now().date())
    turno = st.selectbox("Turno", ["Manhã", "Tarde", "Noite"])
with col2:
    operador = st.selectbox("Operador", ["Gilton", "Leôncio", "Marcos R"])
    maquina = st.selectbox("Máquina", ["ITL273", "ITL168", "SLITTER"])

status = st.selectbox("Status da Máquina", ["Operando", "Parada", "Manutenção", "Aguardando Insumo", "Outro"])

st.markdown("### 📸 Fotos por etapa")
for etapa in ETAPAS:
    nova_foto = st.camera_input(f"Tirar foto — {etapa}")
    if nova_foto:
        st.session_state.fotos[etapa].append(nova_foto)
        st.success(f"Foto registrada em {etapa} ✔️")

# -----------------------------
# BOTÕES
# -----------------------------
colA, colB = st.columns(2)
with colA:
    if st.button("🗑️ Limpar fotos"):
        st.session_state.fotos = {etapa: [] for etapa in ETAPAS}
        st.warning("Fotos removidas.")
with colB:
    salvar = st.button("💾 Salvar relatório")

# -----------------------------
# FUNÇÃO: upload para Google Drive
# -----------------------------
def upload_file_to_drive(drive_obj, local_path, drive_title, parent_id):
    f = drive_obj.CreateFile({'title': drive_title, 'parents': [{'id': parent_id}]})
    f.SetContentFile(local_path)
    f.Upload()
    return f.get('id')

# -----------------------------
# SALVAR RELATÓRIO NO DRIVE
# -----------------------------
if salvar:
    if not operador or not maquina:
        st.error("❗ Preencha todos os campos obrigatórios!")
    else:
        try:
            # Criar pasta principal
            carimbo = datetime.now().strftime("%Y-%m-%d_%H-%M-%S")
            pasta_nome = f"{carimbo}_{turno}_{operador}"

            pasta_metadata = {
                'title': pasta_nome,
                'parents': [{'id': PASTA_PRINCIPAL_ID}],
                'mimeType': 'application/vnd.google-apps.folder'
            }
            pasta_drive = drive.CreateFile(pasta_metadata)
            pasta_drive.Upload()
            pasta_id = pasta_drive['id']

            # Upload das fotos
            for etapa, lista_fotos in st.session_state.fotos.items():
                for idx, foto in enumerate(lista_fotos, start=1):
                    nome_unico = f"{etapa}_{uuid.uuid4().hex}_{idx}.jpg"
                    with tempfile.NamedTemporaryFile(delete=False, suffix=".jpg") as tmp:
                        tmp.write(foto.getbuffer())
                        tmp_path = tmp.name
                    upload_file_to_drive(drive, tmp_path, nome_unico, pasta_id)
                    os.remove(tmp_path)

            # Criar CSV
            dados = pd.DataFrame([{
                "Data": data.strftime("%d/%m/%Y"),
                "Turno": turno,
                "Operador": operador,
                "Máquina": maquina,
                "Status": status
            }])

            csv_path = os.path.join(tempfile.gettempdir(), f"relatorio_{uuid.uuid4().hex}.csv")
            dados.to_csv(csv_path, index=False, encoding="utf-8-sig")

            upload_file_to_drive(drive, csv_path, "relatorio.csv", pasta_id)
            os.remove(csv_path)

            st.success("✅ Relatório salvo com sucesso no Google Drive!")

            # Limpa estado
            st.session_state.fotos = {etapa: [] for etapa in ETAPAS}
        except Exception as e:
            st.error(f"❌ Erro ao salvar: {e}")