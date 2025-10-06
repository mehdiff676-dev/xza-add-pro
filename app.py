from flask import Flask, request, jsonify
from datetime import datetime
import threading, time, requests, os, json, logging
from byte import Encrypt_ID, encrypt_api  # تأكد من وجود byte.py في نفس المجلد

app = Flask(__name__)
logging.basicConfig(level=logging.INFO)
app.logger.setLevel(logging.INFO)

# ======== إعدادات عامة ========
users_file = "users.json"
JWT_TOKEN = None
users = {}

# ======== معلومات المطور ========
def get_author_info():
    return "API BY : XZANJA"


# ======== جلب التوكن من API خارجي ========
def fetch_token():
    url = "https://jwt-gen-api-v2.onrender.com/token?uid=4187971051&password=16DCDD9313F2B71BC1E406482277E22D5D404F509D2580F8E3BBC316F6421548"
    try:
        response = requests.get(url)
        app.logger.info("📡 استجابة API: %s", response.text)
        if response.status_code == 200:
            data = response.json()
            token = data.get("token", "").strip()
            if token.count('.') == 2:
                app.logger.info("✅ تم جلب التوكن بنجاح.")
                return token
            else:
                app.logger.warning("⚠️ التوكن غير صالح.")
        else:
            app.logger.warning("⚠️ فشل جلب التوكن: %s", response.status_code)
    except Exception as e:
        app.logger.error("🚫 خطأ أثناء جلب التوكن: %s", e)
    return None


# ======== تحديث التوكن كل دقيقة ========
def update_token():
    global JWT_TOKEN
    while True:
        new_token = fetch_token()
        if new_token:
            JWT_TOKEN = new_token
            app.logger.info("🔄 تم تحديث التوكن.")
        else:
            app.logger.warning("🔁 فشل تحديث التوكن.")
        time.sleep(60)


# ======== تحميل المستخدمين ========
def load_users():
    global users
    if os.path.exists(users_file):
        try:
            with open(users_file, "r") as f:
                users = json.load(f)
        except:
            users = {}
    else:
        users = {}


# ======== حفظ المستخدمين ========
def save_users():
    with open(users_file, "w") as f:
        json.dump(users, f, indent=2)


# ======== حساب مدة الانتهاء حسب المدخل ========
def calculate_expiry(time_value, time_unit, permanent):
    now = int(time.time())
    if permanent == "true":
        return None  # حساب دائم
    try:
        value = int(time_value)
    except:
        value = 1  # القيمة الافتراضية يوم واحد

    if time_unit == "seconds":
        expiry = now + value
    elif time_unit == "minutes":
        expiry = now + (value * 60)
    elif time_unit == "hours":
        expiry = now + (value * 3600)
    elif time_unit == "months":
        expiry = now + (value * 30 * 86400)
    elif time_unit == "years":
        expiry = now + (value * 365 * 86400)
    else:
        expiry = now + (value * 86400)
    return expiry


# ======== تنسيق الوقت المتبقي ========
def format_remaining_time(expiry):
    if not expiry:
        return "♾️ دائم"
    remaining = int(expiry - time.time())
    if remaining <= 0:
        return "⛔ انتهت المدة"
    days = remaining // 86400
    hours = (remaining % 86400) // 3600
    minutes = (remaining % 3600) // 60
    return f"{days}d / {hours}h / {minutes}m"


# ======== إرسال طلب الصداقة ========
def send_friend_request(player_id):
    global users
    if not JWT_TOKEN:
        return "⚠️ التوكن غير متاح حاليًا، حاول لاحقًا."

    # إنشاء سجل للمستخدم إذا غير موجود
    if player_id not in users:
        users[player_id] = {"attempts": 0, "added_at": int(time.time()), "expires_at": int(time.time()) + 86400}

    # التحقق من المحاولات
    if users[player_id].get("attempts", 0) >= 6:
        return "❌ وصلت للحد الأقصى للمحاولات (6)"

    enc_id = Encrypt_ID(player_id)
    payload = f"08a7c4839f1e10{enc_id}1801"
    encrypted_payload = encrypt_api(payload)
    url = "https://clientbp.ggblueshark.com/RequestAddingFriend"
    headers = {
        "Authorization": f"Bearer {JWT_TOKEN}",
        "X-Unity-Version": "2018.4.11f1",
        "X-GA": "v1 1",
        "ReleaseVersion": "OB50",
        "Content-Type": "application/x-www-form-urlencoded",
        "Content-Length": str(len(encrypted_payload)),
        "User-Agent": "Dalvik/2.1.0 (Linux; Android 9)",
        "Connection": "close",
    }
    try:
        r = requests.post(url, headers=headers, data=bytes.fromhex(encrypted_payload))
        if r.status_code == 200:
            users[player_id]["attempts"] = users[player_id].get("attempts", 0) + 1
            save_users()
            return True
        else:
            return f"⚠️ فشل الإرسال: {r.status_code} - {r.text}"
    except Exception as e:
        return f"🚫 خطأ أثناء الإرسال: {str(e)}"


# ======== نقطة API ========
@app.route("/xza_add", methods=["GET"])
def xza_add():
    try:
        uid = request.args.get("uid")
        time_value = request.args.get("time", "1")
        time_unit = request.args.get("type", "days")
        permanent = request.args.get("permanent", "false").lower()

        if not uid:
            return jsonify({"error": "UID مطلوب", "developer": get_author_info()}), 400

        expiry = calculate_expiry(time_value, time_unit, permanent)

        # إرسال الطلب
        result = send_friend_request(uid)
        if result is not True:
            return jsonify({"result": result, "developer": get_author_info()}), 400

        now = int(time.time())
        users[uid] = {
            "added_at": now,
            "expires_at": expiry,
            "attempts": users.get(uid, {}).get("attempts", 0),
        }
        save_users()

        return jsonify({
            "status": "✅ تم إرسال الطلب بنجاح.",
            "UID": uid,
            "added_at": datetime.fromtimestamp(now).strftime("%Y-%m-%d %H:%M:%S"),
            "expires_at": "♾️ دائم" if not expiry else datetime.fromtimestamp(expiry).strftime("%Y-%m-%d %H:%M:%S"),
            "remaining_time": format_remaining_time(expiry),
            "attempts_used": users[uid]["attempts"],
            "developer": get_author_info()
        })

    except Exception as e:
        app.logger.error("❌ خطأ في /xza_add: %s", e, exc_info=True)
        return jsonify({"error": "حدث خطأ داخلي", "details": str(e)}), 500


# ======== تشغيل السيرفر ========
if __name__ == "__main__":
    load_users()
    JWT_TOKEN = fetch_token()
    threading.Thread(target=update_token, daemon=True).start()
    app.run(host="0.0.0.0", port=int(os.environ.get("PORT", 5000)))