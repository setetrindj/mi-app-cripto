
import ccxt
import pandas as pd
import ta
import requests
import time
from datetime import datetime

# --- 1. CONFIGURACIÓN PRINCIPAL ---
TOKEN = " 9178245687:AAHDXZB23Ex752vlm3DwQXKNghLyCg_6a0c "
BASE_URL = "https://api." + "telegram.org/bot" + TOKEN

# Pon aquí tus monedas favoritas
MONEDAS = [
    'BTC/USDT', 'ETH/USDT', 'VELVET/USDT', 'PLAY/USDT',
    'H/USDT', 'US/USDT', 'AVAX/USDT', 'LINK/USDT'
]
TEMPORALIDAD = '30m'
MINUTOS_ESPERA = 30  # Revisará el mercado cada 30 minutos

# 2. Conectar con Telegram una sola vez al arrancar
respuesta = requests.get(BASE_URL + "/getUpdates").json()

if not respuesta.get("result"):
    print("❌ ERROR: Abre tu bot en Telegram, escríbele 'hola' y vuelve a pulsar Play.")
else:
    CHAT_ID = respuesta["result"][-1]["message"]["chat"]["id"]
    exchange = ccxt.kraken()

    # Avisar en Telegram que el radar automático ha arrancado
    requests.post(BASE_URL + "/sendMessage", data={
        "chat_id": CHAT_ID,
        "text": f"🤖 *Radar Cripto Automático ACTIVADO*\nVigilando {len(MONEDAS)} monedas cada {TEMPORALIDAD} (RSI + ADX + EMA200 + Volumen).",
        "parse_mode": "Markdown"
    })
    print(f"✅ Conectado a Telegram. Iniciando vigilancia automática cada {MINUTOS_ESPERA} min...\n")

    # 3. BUCLE AUTOMÁTICO CONTINUO
    while True:
        hora_actual = datetime.now().strftime("%H:%M:%S")
        print(f"--- 🔍 Escaneo a las {hora_actual} ---")

        alertas = ""
        contador_senales = 0

        for par in MONEDAS:
            try:
                # Pedimos 220 velas para poder calcular bien la EMA 200
                velas = exchange.fetch_ohlcv(par, timeframe=TEMPORALIDAD, limit=220)
                df = pd.DataFrame(velas, columns=['time', 'open', 'high', 'low', 'close', 'vol'])

                # Indicadores: RSI (14), ADX (14), EMA (200) y Media de Volumen (20)
                df['rsi'] = ta.momentum.RSIIndicator(df['close'], window=14).rsi()
                adx_ind = ta.trend.ADXIndicator(df['high'], df['low'], df['close'], window=14)
                df['adx'] = adx_ind.adx()
                df['+di'] = adx_ind.adx_pos()
                df['-di'] = adx_ind.adx_neg()
                df['ema200'] = ta.trend.EMAIndicator(df['close'], window=200).ema_indicator()
                df['vol_medio'] = df['vol'].rolling(window=20).mean()

                # Última vela cerrada
                ultima = df.iloc[-2]
                precio = ultima['close']
                rsi = ultima['rsi']
                adx = ultima['adx']
                alcista = ultima['+di'] > ultima['-di']
                sobre_ema200 = precio > ultima['ema200']
                alto_volumen = ultima['vol'] > (ultima['vol_medio'] * 1.2) # 20% más volumen que la media

                senal = None

                # --- REGLAS DE ALTA PROBABILIDAD (RSI + ADX + EMA200) ---
                # A) Continuación de tendencia alcista fuerte
                if adx > 25 and alcista and sobre_ema200 and (40 <= rsi <= 52):
                    senal = "🟢 COMPRA EN RETROCESO (Tendencia Alcista + Sobre EMA200)"
                # B) Impulso alcista explosivo con volumen
                elif adx > 25 and alcista and sobre_ema200 and rsi >= 65 and alto_volumen:
                    senal = "🚀 RUPTURA ALCISTA CON VOLUMEN (Fuerza extrema)"
                # C) Continuación de tendencia bajista fuerte
                elif adx > 25 and not alcista and not sobre_ema200 and (48 <= rsi <= 60):
                    senal = "🔴 VENTA EN REBOTE (Tendencia Bajista + Bajo EMA200)"
                # D) Caída fuerte con volumen
                elif adx > 25 and not alcista and not sobre_ema200 and rsi <= 35 and alto_volumen:
                    senal = "🔻 DESPLOME CON VOLUMEN (Fuerza bajista)"
                # E) Extremos en mercado lateral (ADX <= 25) con pico de volumen
                elif adx <= 25 and rsi <= 28 and alto_volumen:
                    senal = "⚡ SOBREVENTA EXTREMA + VOLUMEN (Posible rebote en rango)"
                elif adx <= 25 and rsi >= 72 and alto_volumen:
                    senal = "⚠️ SOBRECOMPRA EXTREMA + VOLUMEN (Posible caída en rango)"

                if senal:
                    contador_senales += 1
                    vol_texto = "Alto 🔥" if alto_volumen else "Normal"
                    ema_texto = "Encima ⬆️" if sobre_ema200 else "Debajo ⬇️"

                    alertas += f"🪙 *{par}* (${precio:.4f})\n"
                    alertas += f"• {senal}\n"
                    alertas += f"• RSI: {rsi:.1f} | ADX: {adx:.1f}\n"
                    alertas += f"• EMA200: {ema_texto} | Vol: {vol_texto}\n\n"
                    print(f"  👉 ¡SEÑAL en {par}! ({senal})")

            except Exception as e:
                print(f"  ⚠️ Error leyendo {par}")

        # Enviar resumen si hubo señales
        if contador_senales > 0:
            mensaje_final = f"🚨 *SEÑALES FUERTES ({TEMPORALIDAD}) - {hora_actual}*\n\n" + alertas
            requests.post(BASE_URL + "/sendMessage", data={
                "chat_id": CHAT_ID,
                "text": mensaje_final,
                "parse_mode": "Markdown"
            })
            print(f"✅ Alerta enviada a Telegram ({contador_senales} señales).")
        else:
            print("😴 Sin señales fuertes en este cierre.")

        # Esperar 30 minutos para el siguiente análisis
        print(f"⏳ Esperando {MINUTOS_ESPERA} minutos para el próximo escaneo...\n")
        time.sleep(MINUTOS_ESPERA * 60)
