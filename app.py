import os
import requests
from flask import Flask, request, jsonify
from descope import DescopeClient
from dotenv import load_dotenv

load_dotenv() # .env dosyasındaki değişkenleri yükler

app = Flask(__name__)

# Ortam değişkenlerinden Descope bilgilerini al
project_id = os.getenv("P320SXtyrxc9pbgMnL1MQ7m7ghax")
management_key = os.getenv("K320gl7znXOAE890TxYsZfvoDx5hRQby34UVNGEium7hHe5jjWnNJ5FqlvtC9uVHriotsbC")

try:
    descope_client = DescopeClient(project_id=project_id, management_key=management_key)
except Exception as e:
    print(f"Descope Client Initialization Failed: {e}")
    exit()

# Sabitler
SLACK_OUTBOUND_APP_ID = "slack"
FOURSQUARE_OUTBOUND_APP_ID = "custom"
GOOGLE_CALENDAR_OUTBOUND_APP_ID = "google-calendar"

@app.route('/slack/events', methods=['POST'])
def handle_slack_events():
    data = request.json
    
    # Slack isteği doğrulaması (Burada Slack'in imza doğrulama mantığı eklenmeli)
    if "challenge" in data:
        return jsonify({"challenge": data["challenge"]})
    
    # Sadece botun mesajları işleme alması için kontrol
    if "event" in data and data["event"]["type"] == "message" and "bot_id" not in data["event"]:
        text = data["event"]["text"]
        user_id = data["event"]["user"]
        channel_id = data["event"]["channel"]
        
        response_text = "Biraz düşünmem lazım..."

        # Basit bir kelime tabanlı mantık
        if "öneri" in text.lower() and ("pizza" in text.lower() or "yemek" in text.lower()):
            # Foursquare API'sinden veri çekmek için Descope'tan token al
            # Buradaki user_id gerçek kullanıcı kimliği olmalı. Slack'ten alınabilir.
            try:
                foursquare_token_response = descope_client.management.outbound_apps.get_token(
                    user_id=user_id, # Bu user_id, Descope'ta kullanıcıya özel olmalı
                    app_id=FOURSQUARE_OUTBOUND_APP_ID
                )
                foursquare_token = foursquare_token_response.json().get('token')

                # Foursquare API çağrısı
                headers = {'Authorization': f'Bearer {foursquare_token}'}
                params = {'ll': '40.7128,-74.0060', 'query': 'pizza'} # Örnek konum ve arama sorgusu
                api_response = requests.get('https://api.foursquare.com/v3/places/search', headers=headers, params=params)
                
                if api_response.status_code == 200:
                    places = api_response.json().get('results', [])
                    if places:
                        response_text = f"İşte yakındaki en iyi 3 pizza mekanı:\n"
                        for place in places[:3]:
                            response_text += f"- *{place['name']}* ({place['location']['address']})\n"
                    else:
                        response_text = "Üzgünüm, yakında pizza mekanı bulamadım."
                else:
                    response_text = f"API'den veri alırken bir hata oluştu: {api_response.status_code}"

            except Exception as e:
                response_text = f"Bir hata oluştu: {e}"
        
        # Google Takvim'e etkinlik ekleme
        elif "toplantı" in text.lower() or "planla" in text.lower():
            # Descope'tan Google Calendar token'ı al
            try:
                google_token_response = descope_client.management.outbound_apps.get_token(
                    user_id=user_id,
                    app_id=GOOGLE_CALENDAR_OUTBOUND_APP_ID
                )
                google_token = google_token_response.json().get('token')

                # Google Calendar API çağrısı
                headers = {'Authorization': f'Bearer {google_token}', 'Content-Type': 'application/json'}
                event = {
                    'summary': 'Ajan Tarafından Oluşturulan Toplantı',
                    'start': {'dateTime': '2025-09-01T10:00:00Z', 'timeZone': 'Europe/Istanbul'},
                    'end': {'dateTime': '2025-09-01T11:00:00Z', 'timeZone': 'Europe/Istanbul'},
                }
                requests.post('https://www.googleapis.com/calendar/v3/calendars/primary/events', headers=headers, json=event)
                
                response_text = "Toplantı takviminize eklendi!"

            except Exception as e:
                response_text = f"Takviminize eklerken hata oluştu: {e}"

        # Yanıtı Slack'e geri gönder
        slack_token = os.getenv("SLACK_BOT_TOKEN") # Slack bot token'ı için ayrı bir değişken
        slack_headers = {'Authorization': f'Bearer {slack_token}', 'Content-Type': 'application/json'}
        payload = {'channel': channel_id, 'text': response_text}
        requests.post('https://slack.com/api/chat.postMessage', headers=slack_headers, json=payload)

    return '', 200

if __name__ == '__main__':
    app.run(port=5000, debug=True)