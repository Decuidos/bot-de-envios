import os
import random
import asyncio
from flask import Flask, request, jsonify
from telethon import TelegramClient
from supabase import create_client

app = Flask(__name__)

# =========================
# VARIABLES DE ENTORNO
# =========================
API_ID = int(os.getenv('30777401'))
API_HASH = os.getenv('5d78e539f77ecbf426d48c346bd5d3e1')
CHAT_ID = int(os.getenv('-1003497250013')) # Grupo Final
STORAGE_ID = int(os.getenv('-1003755291444')) # Canal Almacén

SUPABASE_URL = os.getenv('https://vftssiyzvymljcwlqxry.supabase.co')
SUPABASE_KEY = os.getenv('eyJhbGciOiJIUzI1NiIsInR5cCI6IkpXVCJ9.eyJpc3MiOiJzdXBhYmFzZSIsInJlZiI6InZmdHNzaXl6dnltbGpjd2xxeHJ5Iiwicm9sZSI6InNlcnZpY2Vfcm9sZSIsImlhdCI6MTc2OTI2OTY4NCwiZXhwIjoyMDg0ODQ1Njg0fQ.IAID2gjB7ydnfY2L35svdmPk2U_V8w-se8qD0n6UWWI')


supabase = create_client(SUPABASE_URL, SUPABASE_KEY)

# =========================
# UTILIDAD PARA ASYNC
# =========================
def run_async(coro):
    return asyncio.run(coro)

# =========================
# SUBIDA DE ARCHIVOS
# =========================
@app.route("/api/upload", methods=["POST"])
def upload():
    return run_async(upload_async())

async def upload_async():
    file = request.files["file"]
    seccion = request.form["seccion"]
    topic_id = int(request.form["topic_id"])

    temp_path = f"/tmp/{file.filename}"
    file.save(temp_path)

    async with TelegramClient("/tmp/session", API_ID, API_HASH) as client:
        msg = await client.send_file(STORAGE_ID, temp_path)

        supabase.table("multimedia").insert({
            "nombre": file.filename,
            "telegram_msg_id": msg.id,
            "seccion": seccion,
            "topic_id": topic_id,
            "estado": "pendiente"
        }).execute()

    os.remove(temp_path)
    return jsonify({"status": "success"})

# =========================
# ENVÍO DE LOTES
# =========================
@app.route("/api/send-batch")
def send_batch():
    return run_async(send_batch_async())

async def send_batch_async():
    res = supabase.table("multimedia").select("*").eq("estado", "pendiente").execute()
    pendientes = res.data

    if not pendientes:
        return jsonify({"message": "😴 Todas las secciones están vacías."})

    secciones = list(set(x["seccion"] for x in pendientes))
    reporte = []

    async with TelegramClient("/tmp/session", API_ID, API_HASH) as client:
        for sec in secciones:
            lote = [x for x in pendientes if x["seccion"] == sec]

            cantidad = random.randint(1, min(len(lote), 10))
            a_enviar = lote[:cantidad]

            msg_ids = [x["telegram_msg_id"] for x in a_enviar]
            topic_id = a_enviar[0]["topic_id"]

            await client.forward_messages(
                CHAT_ID,
                msg_ids,
                from_peer=STORAGE_ID,
                top_msg_id=topic_id
            )

            ids_db = [x["id"] for x in a_enviar]
            supabase.table("multimedia") \
                .update({"estado": "enviado"}) \
                .in_("id", ids_db) \
                .execute()

            reporte.append(f"{sec}: {len(a_enviar)} enviados")

    return jsonify({"message": "✅ Ciclo completado: " + ", ".join(reporte)})
