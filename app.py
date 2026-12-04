import io
import os
import tempfile
import time
import fal_client
import google.generativeai as genai
from PIL import Image
import replicate
import requests
import streamlit as st
from supabase import Client, create_client

# --- Page Configuration & Styling ---
st.set_page_config(
    page_title="KPSPOINT AI Studio", page_icon="🚀", layout="centered"
)

# Custom CSS for Mobile Responsive, Fixed Chat Input & Sticky Category Navbar
st.markdown(
    """
    <style>
        .stApp {
            background-color: #0e1117;
            color: #ffffff;
        }
        #MainMenu {visibility: hidden;}
        footer {visibility: hidden;}

        .kps-header {
            display: flex;
            align-items: center;
            padding: 10px 0px;
            border-bottom: 1px solid #30363d;
            margin-bottom: 8px;
        }
        .kps-logo {
            font-size: 24px;
            font-weight: bold;
            color: #4F8BF9;
            text-decoration: none;
        }

        /* --- STICKY CATEGORY NAVBAR (Main content only) --- */
        .main div.row-widget.stRadio {
            position: sticky;
            top: 2.8rem;
            z-index: 999;
            background-color: #0e1117;
            padding: 8px 10px;
            border: 1px solid #30363d;
            border-radius: 10px;
            box-shadow: 0 4px 12px rgba(0, 0, 0, 0.45);
        }

        @media screen and (max-width: 768px) {
            .main div.row-widget.stRadio {
                top: 2.5rem;
                overflow-x: auto;
            }
            .stChatInput {
                position: fixed !important;
                bottom: 10px !important;
                left: 10px !important;
                right: 120px !important;
                padding: 0px !important;
                background-color: #0e1117 !important;
                z-index: 999999 !important;
            }
            .main .block-container {
                padding-bottom: 110px;
            }
        }
    </style>
""",
    unsafe_allow_html=True,
)

# --- KPSPOINT Custom Header ---
st.markdown(
    """
    <div class="kps-header">
        <span class="kps-logo">🚀 KPSPOINT AI Studio</span>
    </div>
""",
    unsafe_allow_html=True,
)

# --- API & Cached Clients Configuration (Faster Speed) ---
genai.configure(api_key=st.secrets["GEMINI_API_KEY"])
os.environ["REPLICATE_API_TOKEN"] = st.secrets["REPLICATE_API_TOKEN"]
os.environ["FAL_KEY"] = st.secrets["FAL_KEY"]

SYSTEM_INSTRUCTION = """
You are the AI assistant for KPSPOINT AI Studio. 
Rules:
1. Reply in the same language or script that the user uses to ask the question (e.g., if asked in Malayalam, reply in Malayalam; if asked in English, reply in English; if asked in Manglish, reply accordingly).
2. Be helpful, precise, and polite.
"""


@st.cache_resource
def init_supabase() -> Client:
  url: str = st.secrets["SUPABASE_URL"]
  key: str = st.secrets["SUPABASE_KEY"]
  return create_client(url, key)


@st.cache_resource
def init_gemini_model():
  return genai.GenerativeModel(
      model_name="gemini-3.5-flash-lite", system_instruction=SYSTEM_INSTRUCTION
  )


supabase = init_supabase()
model = init_gemini_model()


# --- Helper Functions ---
def get_user_credits(email):
  try:
    response = (
        supabase.table("subscriptions")
        .select("credits")
        .eq("email", email)
        .execute()
    )
    if response.data:
      return int(response.data[0]["credits"])
    else:
      supabase.table("subscriptions").insert(
          {"email": email, "credits": 100}
      ).execute()
      return 100
  except Exception as e:
    st.error(f"Database Error: {e}")
    return None


def deduct_credits(email, amount):
  current_credits = get_user_credits(email)
  if current_credits is None:
    return 0
  new_credits = max(0, int(current_credits - int(amount)))
  supabase.table("subscriptions").update({"credits": new_credits}).eq(
      "email", email
  ).execute()
  return new_credits


# --- Session State Initialization ---
if "user_email" not in st.session_state:
  st.session_state.user_email = ""
if "chat_counter" not in st.session_state:
  st.session_state.chat_counter = 0

# --- Check Payment Return from Cashfree ---
query_params = st.query_params
if "order_id" in query_params and "email" in query_params:
  return_order_id = query_params["order_id"]
  return_email = query_params["email"]

  try:
    app_id = st.secrets["CASHFREE_APP_ID"]
    secret_key = st.secrets["CASHFREE_SECRET_KEY"]
    url_cf_verify = f"https://api.cashfree.com/pg/orders/{return_order_id}"

    headers = {
        "accept": "application/json",
        "x-client-id": app_id,
        "x-client-secret": secret_key,
        "x-api-version": "2023-08-01",
    }

    response = requests.get(url_cf_verify, headers=headers)
    if response.status_code == 200:
      order_data = response.json()
      if order_data.get("order_status") == "PAID":
        st.session_state.user_email = return_email
        raw_amount = order_data.get("order_amount", 100)
        paid_amount = float(raw_amount) if raw_amount else 100.0
        added_credits = int(paid_amount)

        current_credits = get_user_credits(return_email)
        if current_credits is not None:
          new_credits = int(current_credits) + added_credits
          supabase.table("subscriptions").update({"credits": new_credits}).eq(
              "email", return_email
          ).execute()
          st.success(
              f"🎉 Payment Successful! {added_credits} Credits added to your"
              " account."
          )
          st.query_params.clear()
          st.rerun()
  except Exception as e:
    st.error(f"Payment verification error: {e}")


# --- Sidebar UI ---
with st.sidebar:
  st.subheader("🔐 Login / Sign Up")
  with st.form("login_form"):
    email_input = st.text_input(
        "Enter your email to start:", value=st.session_state.user_email
    )
    login_submitted = st.form_submit_button("Login 🚀")

    if login_submitted:
      cleaned_email = email_input.strip().lower()
      if cleaned_email and "@" in cleaned_email:
        st.session_state.user_email = cleaned_email
        st.rerun()
      else:
        st.warning("Please enter a valid email!")

  if st.session_state.user_email:
    user_email = st.session_state.user_email
    credits = get_user_credits(user_email)
    st.success(f"Logged in: {user_email}")
    if credits is not None:
      st.metric("💰 Your Credits", credits)

    st.markdown("---")
    st.subheader("💳 Recharge Credits")

    payment_gateway = st.radio(
        "Select Payment Method:", ["Cashfree (INR)", "PayPal (USD/Global)"]
    )

    if payment_gateway == "Cashfree (INR)":
      st.write(
          "**Rate:** ₹1 = 1 Credit (Minimum ₹100)\n*Supports UPI, Cards, Net"
          " Banking*"
      )
      custom_amount = st.number_input(
          "Enter amount in INR (Min ₹100):",
          min_value=100.0,
          step=10.0,
          value=100.0,
      )
      calculated_credits = int(custom_amount)
      st.info(f"🎁 You will get: **{calculated_credits} Credits**")

      if st.button(f"Pay ₹{custom_amount} via Cashfree 🚀"):
        try:
          app_id = st.secrets["CASHFREE_APP_ID"]
          secret_key = st.secrets["CASHFREE_SECRET_KEY"]
          url_cf = "https://api.cashfree.com/pg/orders"

          headers = {
              "accept": "application/json",
              "content-type": "application/json",
              "x-client-id": app_id,
              "x-client-secret": secret_key,
              "x-api-version": "2023-08-01",
          }

          order_id = f"order_{int(time.time())}"
          app_url = "https://kpspoint-ai.streamlit.app"

          payload = {
              "order_id": order_id,
              "order_amount": float(custom_amount),
              "order_currency": "INR",
              "customer_details": {
                  "customer_id": f"cust_{int(time.time())}",
                  "customer_phone": "9999999999",
                  "customer_name": user_email.split("@")[0],
                  "customer_email": user_email,
              },
              "order_meta": {
                  "return_url": (
                      f"{app_url}/?order_id={order_id}&email={user_email}"
                  )
              },
          }

          response = requests.post(url_cf, json=payload, headers=headers)
          if response.status_code in [200, 201]:
            res_data = response.json()
            payment_link = res_data.get("payment_link") or res_data.get(
                "link_url"
            )
            if not payment_link and "payment_session_id" in res_data:
              payment_link = (
                  f"https://payments.cashfree.com/order/#{res_data['payment_session_id']}"
              )

            if payment_link:
              st.success("Payment Link Generated!")
              st.markdown(
                  f"👉 <a href='{payment_link}' target='_blank'"
                  f" style='color: #4F8BF9; font-size: 18px; font-weight:"
                  f" bold;'>Click here to Pay ₹{custom_amount} 🚀</a>",
                  unsafe_allow_html=True,
              )
            else:
              st.error("Payment link could not be generated!")
          else:
            st.error(f"Cashfree Error: {response.text}")
        except Exception as e:
          st.error(f"Connection Error: {e}")

    else:  # PayPal Gateway
      st.write(
          "**Rate:** $1 = 80 Credits (Minimum $2)\n*Supports International"
          " Cards & PayPal Wallet*"
      )
      paypal_usd = st.number_input(
          "Enter amount in USD (Min $2):",
          min_value=2.0,
          step=1.0,
          value=5.0,
      )
      paypal_credits = int(paypal_usd * 80)
      st.info(f"🎁 You will get: **{paypal_credits} Credits**")

      if st.button(f"Pay ${paypal_usd} via PayPal 🌍"):
        try:
          client_id = st.secrets.get("PAYPAL_CLIENT_ID")
          client_secret = st.secrets.get("PAYPAL_SECRET") or st.secrets.get(
              "PAYPAL_CLIENT_SECRET"
          )

          if not client_id or not client_secret:
            st.error(
                "PayPal Secrets missing! Add PAYPAL_CLIENT_ID and"
                " PAYPAL_SECRET (or PAYPAL_CLIENT_SECRET) in Secrets."
            )
          else:
            paypal_url = "https://api-m.paypal.com/v1/oauth2/token"
            auth_response = requests.post(
                paypal_url,
                auth=(client_id, client_secret),
                data={"grant_type": "client_credentials"},
            )

            if auth_response.status_code == 200:
              access_token = auth_response.json().get("access_token")
              order_url = "https://api-m.paypal.com/v2/checkout/orders"
              headers = {
                  "Content-Type": "application/json",
                  "Authorization": f"Bearer {access_token}",
              }
              payload = {
                  "intent": "CAPTURE",
                  "purchase_units": [{
                      "amount": {
                          "currency_code": "USD",
                          "value": f"{paypal_usd:.2f}",
                      }
                  }],
                  "application_context": {
                      "return_url": "https://kpspoint-ai.streamlit.app",
                      "cancel_url": "https://kpspoint-ai.streamlit.app",
                  },
              }
              order_res = requests.post(
                  order_url, json=payload, headers=headers
              )
              if order_res.status_code in [200, 201]:
                order_data = order_res.json()
                approve_link = next(
                    (
                        item["href"]
                        for item in order_data.get("links", [])
                        if item["rel"] == "approve"
                    ),
                    None,
                )
                if approve_link:
                  st.success("PayPal Link Generated!")
                  st.markdown(
                      f"👉 <a href='{approve_link}' target='_blank'"
                      f" style='color: #4F8BF9; font-size: 18px; font-weight:"
                      f" bold;'>Click here to Pay ${paypal_usd} via PayPal"
                      " 🌍</a>",
                      unsafe_allow_html=True,
                  )
                else:
                  st.error("PayPal approval link not found.")
              else:
                st.error(f"PayPal Order Error: {order_res.text}")
            else:
              st.error(f"PayPal Auth Error: {auth_response.text}")
        except Exception as e:
          st.error(f"PayPal Connection Error: {e}")

    if st.button("Sign Out 🚪"):
      st.session_state.user_email = ""
      st.session_state.messages = []
      st.session_state.chat_counter = 0
      st.rerun()

# --- Main App UI ---
current_user = st.session_state.user_email
if not current_user:
  st.markdown(
      "<h1 style='text-align: center; color: #4F8BF9;'>🚀 Welcome to KPSPOINT"
      " AI Studio</h1>",
      unsafe_allow_html=True,
  )
  st.markdown(
      "<h3 style='text-align: center; color: gray;'>Please enter your email"
      " in the sidebar to start.</h3>",
      unsafe_allow_html=True,
  )
  st.stop()

credits = get_user_credits(current_user)
if credits is None:
  st.stop()
if credits <= 0:
  st.error(
      "❌ You have 0 credits left! Please recharge from the sidebar to"
      " continue."
  )
  st.stop()

# --- Sticky Mode Selection ---
ai_mode = st.radio(
    "Choose Service Category:",
    [
        "💬 AI Chat & Voice",
        "🎥 fal.ai Video Studio",
        "🎨 fal.ai Image Studio",
        "🔊 fal.ai Audio Studio",
        "🧊 fal.ai 3D Studio",
    ],
    horizontal=True,
)

st.markdown("---")

# ==================== 1. AI CHAT & VOICE ====================
if ai_mode == "💬 AI Chat & Voice":
  st.title("🤖 AI Assistant (Chat, Image & Voice)")
  st.info(
      "🎁 **1 Credit = 10 Chats** (ഓരോ 10 ചാറ്റിനും 1 Credit മാത്രമേ കുറയൂ)"
  )

  if "messages" not in st.session_state:
    st.session_state.messages = []
  if "chat_session" not in st.session_state:
    st.session_state.chat_session = model.start_chat(history=[])
  if "img_uploader_key" not in st.session_state:
    st.session_state.img_uploader_key = 0

  # Keep latest 40 messages in UI memory for smooth performance
  if len(st.session_state.messages) > 40:
    st.session_state.messages = st.session_state.messages[-40:]

  for message in st.session_state.messages:
    with st.chat_message(message["role"]):
      if message.get("image"):
        st.image(message["image"], width=250)
      if message.get("audio"):
        st.audio(message["audio"])
      if message.get("content"):
        st.markdown(message["content"])

  st.markdown("### 🎙️ Voice Input (Optional)")
  audio_file = st.audio_input("Speak your message:")
  send_voice = False
  if audio_file is not None:
    send_voice = st.button("🚀 Send Voice Query", key="btn_send_voice")

  st.markdown("### 🖼️ Image Query (Optional)")
  uploaded_chat_img = st.file_uploader(
      "Upload an Image to ask AI:",
      type=["jpg", "png", "jpeg"],
      key=f"chat_img_{st.session_state.img_uploader_key}",
  )
  img_question = ""
  send_image = False
  if uploaded_chat_img is not None:
    st.image(uploaded_chat_img, caption="Selected Image", width=220)
    img_question = st.text_input(
        "What do you want to ask about this image? (Optional)",
        placeholder="e.g., Explain this image in Malayalam",
        key="img_q_input",
    )
    send_image = st.button("🔍 Ask AI about Image", key="btn_send_img")

  text_prompt = st.chat_input("Ask AI anything...")

  action_type = None
  user_text = ""
  img_bytes = None
  audio_bytes = None

  if text_prompt and text_prompt.strip():
    action_type = "text"
    user_text = text_prompt.strip()
  elif send_voice and audio_file is not None:
    action_type = "voice"
    audio_bytes = audio_file.getvalue()
    user_text = "🎙️ Voice Message"
  elif send_image and uploaded_chat_img is not None:
    action_type = "image"
    img_bytes = uploaded_chat_img.getvalue()
    user_text = (
        img_question.strip()
        if img_question and img_question.strip()
        else "Please analyze this image."
    )

  if action_type is not None:
    if credits < 1:
      st.error("❌ Not enough credits!")
    else:
      with st.chat_message("user"):
        if img_bytes:
          st.image(img_bytes, width=250)
        if audio_bytes:
          st.audio(audio_bytes)
        st.markdown(user_text)

      st.session_state.messages.append({
          "role": "user",
          "content": user_text,
          "image": img_bytes,
          "audio": audio_bytes,
      })

      with st.chat_message("assistant"):
        with st.spinner("⏳ Thinking..."):
          try:
            if action_type == "text":
              response = st.session_state.chat_session.send_message(user_text)
            elif action_type == "voice":
              response = model.generate_content([
                  {"mime_type": "audio/wav", "data": audio_bytes},
                  (
                      "Listen to this audio query and answer accordingly in"
                      " the same language."
                  ),
              ])
            elif action_type == "image":
              img = Image.open(io.BytesIO(img_bytes))
              response = model.generate_content([img, user_text])

            reply_text = response.text
            st.markdown(reply_text)
            st.session_state.messages.append({
                "role": "assistant",
                "content": reply_text,
                "image": None,
                "audio": None,
            })

            # 1 Credit deducted for every 10 chats
            st.session_state.chat_counter += 1
            if st.session_state.chat_counter >= 10:
              deduct_credits(current_user, 1)
              st.session_state.chat_counter = 0

            if action_type == "image":
              st.session_state.img_uploader_key += 1

            st.rerun()
          except Exception as e:
            st.error(f"Error: {e}")
# ==================== 2. fal.ai VIDEO STUDIO ====================
elif ai_mode == "🎥 fal.ai Video Studio":
  st.title("🎥 fal.ai Advanced Video Studio")

  video_models = {
      "H3 Max Reference to Video (₹10/sec)": {
          "ref": "minimax/h3-max/reference-to-video",
          "rate": 10,
          "type": "sec",
      },
      "H3 Max Image to Video (₹6/sec)": {
          "ref": "minimax/h3-max/image-to-video",
          "rate": 6,
          "type": "sec",
      },
      "H3 Max Text to Video (₹6/sec)": {
          "ref": "minimax/h3-max/text-to-video",
          "rate": 6,
          "type": "sec",
      },
      "H3 Max Turbo Image to Video (₹4/sec)": {
          "ref": "minimax/h3-max-turbo/image-to-video",
          "rate": 4,
          "type": "sec",
      },
      "H3 Max Turbo Text to Video (₹4/sec)": {
          "ref": "minimax/h3-max-turbo/text-to-video",
          "rate": 4,
          "type": "sec",
      },
      "Kling Video v2.5 Turbo Pro (₹15/sec)": {
          "ref": "fal-ai/kling-video/v2.5-turbo/pro/image-to-video",
          "rate": 15,
          "type": "sec",
      },
      "Kling Video v3 Image to Video Pro (₹24/sec)": {
          "ref": "fal-ai/kling-video/v3/pro/image-to-video",
          "rate": 24,
          "type": "sec",
      },
      "Kling Video v3 Text to Video Pro (₹24/sec)": {
          "ref": "fal-ai/kling-video/v3/pro/text-to-video",
          "rate": 24,
          "type": "sec",
      },
      "Seedance 2 Reference to Video (₹39/sec - Fixed 5s/10s/15s)": {
          "ref": "bytedance/seedance-2.0/reference-to-video",
          "rate": 39,
          "type": "seedance",
      },
      "Seedance 2 Image to Video (₹39/sec - Fixed 5s/10s/15s)": {
          "ref": "bytedance/seedance-2.0/image-to-video",
          "rate": 39,
          "type": "seedance",
      },
  }

  selected_v_model = st.selectbox(
      "Select Video Model:", list(video_models.keys())
  )
  v_info = video_models[selected_v_model]

  v_prompt = st.text_area("Enter video prompt:")
  uploaded_v_img = st.file_uploader(
      "Upload Source Image (if required):", type=["jpg", "png", "jpeg"]
  )

  cost = 0
  duration = 5

  if v_info["type"] == "seedance":
    duration = st.selectbox("Select Video Duration (Seconds):", [5, 10, 15])
    cost = int(duration * v_info["rate"])
  elif v_info["type"] == "sec":
    duration = st.number_input("Duration (Seconds):", 1, 60, 5)
    cost = int(duration * v_info["rate"])
  else:
    cost = v_info["rate"]

  st.info(f"💰 Total Cost: **{cost} Credits (₹{cost})**")

  if st.button("Generate Video 🎬"):
    if not v_prompt.strip():
      st.warning("Please enter a prompt!")
    elif credits < cost:
      st.error("❌ Not enough credits!")
    else:
      with st.spinner("⏳ Generating video via fal.ai..."):
        try:
          inputs = {"prompt": v_prompt.strip()}
          if uploaded_v_img:
            img_url = fal_client.upload(
                uploaded_v_img.getvalue(), "image/jpeg"
            )
            inputs["image_url"] = img_url

          if v_info["type"] == "seedance":
            # Seedance 2.0 expects duration as a string ("5", "10", "15")
            inputs["duration"] = str(duration)
          elif v_info["type"] == "sec":
            inputs["duration"] = duration

          handler = fal_client.submit(v_info["ref"], arguments=inputs)
          result = handler.get()
          video_url = (
              result.get("video", {}).get("url")
              or result.get("video_url")
              or result[0]
          )

          st.video(video_url)
          deduct_credits(current_user, cost)
          st.success(f"✅ Video generated & {cost} credits deducted!")
        except Exception as e:
          st.error(f"Error: {e}")

# ==================== 3. fal.ai IMAGE STUDIO ====================
elif ai_mode == "🎨 fal.ai Image Studio":
  st.title("🎨 fal.ai Advanced Image Studio")

  image_models = {
      "FLUX.1 Schnell (₹1 per Megapixel)": {
          "ref": "fal-ai/flux/schnell",
          "cost": 1,
      },
      "Z Image Turbo (₹1 per Megapixel)": {
          "ref": "fal-ai/z-image/turbo",
          "cost": 1,
      },
      "Nano Banana (₹16 per image)": {"ref": "fal-ai/nano-banana", "cost": 16},
      "Nano Banana 2 (₹18 per image)": {
          "ref": "fal-ai/nano-banana-2",
          "cost": 18,
      },
      "Nano Banana Pro (₹25 per image)": {
          "ref": "fal-ai/nano-banana-pro",
          "cost": 25,
      },
      "GPT Image 2 API (₹150 per unit)": {
          "ref": "openai/gpt-image-2",
          "cost": 150,
      },
  }

  selected_i_model = st.selectbox(
      "Select Image Model:", list(image_models.keys())
  )
  i_info = image_models[selected_i_model]

  i_prompt = st.text_input("Enter image prompt:")
  st.info(f"💰 Cost: **{i_info['cost']} Credits (₹{i_info['cost']})**")

  if st.button("Generate Image 🖼️"):
    if not i_prompt.strip():
      st.warning("Please enter a prompt!")
    elif credits < i_info["cost"]:
      st.error("❌ Not enough credits!")
    else:
      with st.spinner("⏳ Generating image via fal.ai..."):
        try:
          handler = fal_client.submit(
              i_info["ref"], arguments={"prompt": i_prompt.strip()}
          )
          result = handler.get()
          img_url = (
              result.get("images", [{}])[0].get("url")
              or result.get("image", {}).get("url")
              or result[0]
          )

          st.image(img_url)
          deduct_credits(current_user, i_info["cost"])
          st.success(f"✅ Image generated & {i_info['cost']} credits deducted!")
        except Exception as e:
          st.error(f"Error: {e}")

# ==================== 4. fal.ai AUDIO STUDIO ====================
elif ai_mode == "🔊 fal.ai Audio Studio":
  st.title("🔊 fal.ai Audio & TTS Studio")

  audio_models = {
      "Gemini 3.1 Flash TTS (₹10 per 1000 chars)": {
          "ref": "fal-ai/gemini-3.1-flash-tts",
          "rate": 10,
      },
      "xAI Text to Speech (₹6 per 1000 chars)": {
          "ref": "xai/tts/v1",
          "rate": 6,
      },
      "ElevenLabs TTS Turbo v2.5 (₹11 per 1000 chars)": {
          "ref": "fal-ai/elevenlabs/tts/turbo-v2.5",
          "rate": 11,
      },
      "ElevenLabs Multilingual v2 (₹20 per 1000 chars)": {
          "ref": "fal-ai/elevenlabs/tts/multilingual-v2",
          "rate": 20,
      },
      "MiniMax Speech-02 HD (₹20 per 1000 chars)": {
          "ref": "fal-ai/minimax/speech-02-hd",
          "rate": 20,
      },
      "Elevenlabs Sound Effects V2 (₹1 per 53 sec)": {
          "ref": "fal-ai/elevenlabs/sound-effects/v2",
          "rate": 1,
      },
  }

  selected_a_model = st.selectbox(
      "Select Audio Model:", list(audio_models.keys())
  )
  a_info = audio_models[selected_a_model]

  audio_text = st.text_area("Enter text for TTS or Sound Effect:")
  cost = a_info["rate"] if "chars" in selected_a_model else 1

  st.info(f"💰 Cost: **{cost} Credits (₹{cost})**")

  if st.button("Generate Audio 🔊"):
    if not audio_text.strip():
      st.warning("Please enter text!")
    elif credits < cost:
      st.error("❌ Not enough credits!")
    else:
      with st.spinner("⏳ Generating audio via fal.ai..."):
        try:
          arguments = {
              "text": audio_text.strip(),
              "prompt": audio_text.strip(),
          }

          handler = fal_client.submit(a_info["ref"], arguments=arguments)
          result = handler.get()
          audio_url = (
              result.get("audio", {}).get("url")
              or result.get("audio_url")
              or result[0]
          )

          st.audio(audio_url)
          deduct_credits(current_user, cost)
          st.success(f"✅ Audio generated & {cost} credits deducted!")
        except Exception as e:
          st.error(f"Error: {e}")

# ==================== 5. fal.ai 3D STUDIO ====================
elif ai_mode == "🧊 fal.ai 3D Studio":
  st.title("🧊 fal.ai 3D Model Studio")

  models_3d = {
      "Tripo H3.1 Image/Text to 3D (₹3)": {
          "ref": "tripo3d/h3.1/image-to-3d",
          "cost": 3,
      },
      "Trellis (₹5)": {"ref": "fal-ai/trellis", "cost": 5},
      "Trellis 2 (₹9)": {"ref": "fal-ai/trellis-2", "cost": 9},
      "Sam 3 3D Objects (₹5)": {"ref": "fal-ai/sam-3/3d-objects", "cost": 5},
      "Meshy 6 Preview (₹140)": {
          "ref": "fal-ai/meshy/v6-preview/image-to-3d",
          "cost": 140,
      },
  }

  selected_3d = st.selectbox("Select 3D Model:", list(models_3d.keys()))
  t_info = models_3d[selected_3d]

  prompt_3d = st.text_input("Enter 3D prompt / upload image:")
  uploaded_3d_img = st.file_uploader(
      "Upload Source Image (if needed):", type=["jpg", "png", "jpeg"]
  )

  st.info(f"💰 Cost: **{t_info['cost']} Credits (₹{t_info['cost']})**")

  if st.button("Generate 3D Model 🧊"):
    if credits < t_info["cost"]:
      st.error("❌ Not enough credits!")
    else:
      with st.spinner("⏳ Generating 3D model via fal.ai..."):
        try:
          inputs = {"prompt": prompt_3d.strip() if prompt_3d else ""}
          if uploaded_3d_img:
            inputs["image_url"] = fal_client.upload(
                uploaded_3d_img.getvalue(), "image/jpeg"
            )

          handler = fal_client.submit(t_info["ref"], arguments=inputs)
          result = handler.get()
          st.success(
              f"✅ 3D Model generated successfully & {t_info['cost']} credits"
              " deducted!"
          )
          st.json(result)
        except Exception as e:
          st.error(f"Error: {e}")
