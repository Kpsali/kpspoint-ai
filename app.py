 import base64
import io
import os
import tempfile
import time
import fal_client
from google import genai as google_genai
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


def get_secret_value(key_name: str) -> str:
  try:
    val = st.secrets.get(key_name, "")
    return str(val).strip() if val is not None else ""
  except Exception:
    return ""


gemini_api_key = get_secret_value("GEMINI_API_KEY")
replicate_token = get_secret_value("REPLICATE_API_TOKEN")
fal_key = get_secret_value("FAL_KEY")
supabase_url = get_secret_value("SUPABASE_URL")
supabase_key = get_secret_value("SUPABASE_KEY")

missing_keys = [
    name
    for name, val in [
        ("GEMINI_API_KEY", gemini_api_key),
        ("FAL_KEY", fal_key),
        ("SUPABASE_URL", supabase_url),
        ("SUPABASE_KEY", supabase_key),
    ]
    if not val
]

if missing_keys:
  st.error(
      "❌ Missing required keys in Streamlit Secrets: "
      + ", ".join(missing_keys)
      + ". Please check Settings -> Secrets and reboot the app."
  )
  st.stop()

# --- API & Cached Clients Configuration ---
genai.configure(api_key=gemini_api_key)
if replicate_token:
  os.environ["REPLICATE_API_TOKEN"] = replicate_token
os.environ["FAL_KEY"] = fal_key

SYSTEM_INSTRUCTION = """
You are the AI assistant for KPSPOINT AI Studio. 
Rules:
1. Reply in the same language or script that the user uses to ask the question (e.g., if asked in Malayalam, reply in Malayalam; if asked in English, reply in English; if asked in Manglish, reply accordingly).
2. Be helpful, precise, and polite.
"""


@st.cache_resource
def init_supabase(url_val: str, key_val: str) -> Client:
  return create_client(url_val, key_val)


@st.cache_resource
def init_gemini_model():
  return genai.GenerativeModel(
      model_name="gemini-3.5-flash-lite", system_instruction=SYSTEM_INSTRUCTION
  )


@st.cache_resource
def init_omni_client(api_key_val: str):
  return google_genai.Client(
      api_key=api_key_val, http_options={"api_version": "v1beta"}
  )


supabase = init_supabase(supabase_url, supabase_key)
model = init_gemini_model()
omni_client = init_omni_client(gemini_api_key)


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

if "replicate_result" not in st.session_state:
  st.session_state.replicate_result = None
if "omni_video_bytes" not in st.session_state:
  st.session_state.omni_video_bytes = None
if "omni_last_bill" not in st.session_state:
  st.session_state.omni_last_bill = None

# --- Check Payment Return from Cashfree ---
query_params = st.query_params
if "order_id" in query_params and "email" in query_params:
  return_order_id = query_params["order_id"]
  return_email = query_params["email"]

  try:
    app_id = get_secret_value("CASHFREE_APP_ID")
    secret_key = get_secret_value("CASHFREE_SECRET_KEY")
    if app_id and secret_key:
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
          app_id = get_secret_value("CASHFREE_APP_ID")
          secret_key = get_secret_value("CASHFREE_SECRET_KEY")
          if not app_id or not secret_key:
            st.error("Cashfree API keys missing in Secrets.")
          else:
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

    else:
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

      formatted_usd = (
          str(int(paypal_usd))
          if float(paypal_usd).is_integer()
          else f"{paypal_usd:.2f}"
      )
      paypal_me_url = f"https://paypal.me/kpyard/{formatted_usd}"

      st.link_button(
          f"Pay ${formatted_usd} via PayPal 🌍",
          paypal_me_url,
          use_container_width=True,
      )

    if st.button("Sign Out 🚪"):
      st.session_state.user_email = ""
      st.session_state.messages = []
      st.session_state.chat_counter = 0
      st.session_state.replicate_result = None
      st.session_state.omni_video_bytes = None
      st.session_state.omni_last_bill = None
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
        "🎬 Gemini Omni Video",
        "🎨 fal.ai Image Studio",
        "🔊 fal.ai Audio Studio",
        "🧊 fal.ai 3D Studio",
        "🚀 Replicate AI Studio",
    ],
    horizontal=True,
)

st.markdown("---")

# ==================== 1. AI CHAT & VOICE ====================
if ai_mode == "💬 AI Chat & Voice":
  st.title("🤖 AI Assistant (Chat, Image & Voice)")
  st.info("🎁 **1 Credit = 10 Chats**")

  if "messages" not in st.session_state:
    st.session_state.messages = []
  if "chat_session" not in st.session_state:
    st.session_state.chat_session = model.start_chat(history=[])
  if "img_uploader_key" not in st.session_state:
    st.session_state.img_uploader_key = 0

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
        placeholder="e.g., Explain this image",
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
      "Seedance 2.0 Reference to Video (480p)": {
          "ref": "bytedance/seedance-2.0/reference-to-video",
          "rate": 33,
          "res": "480p",
      },
      "Seedance 2.0 Reference to Video (720p)": {
          "ref": "bytedance/seedance-2.0/reference-to-video",
          "rate": 56,
          "res": "720p",
      },
      "Seedance 2.0 Reference to Video (1080p)": {
          "ref": "bytedance/seedance-2.0/reference-to-video",
          "rate": 151,
          "res": "1080p",
      },
      "Seedance 2.0 Reference to Video (4K)": {
          "ref": "bytedance/seedance-2.0/reference-to-video",
          "rate": 195,
          "res": "4k",
      },
      "Seedance 2.0 Image to Video (480p)": {
          "ref": "bytedance/seedance-2.0/image-to-video",
          "rate": 31,
          "res": "480p",
      },
      "Seedance 2.0 Image to Video (720p)": {
          "ref": "bytedance/seedance-2.0/image-to-video",
          "rate": 40,
          "res": "720p",
      },
      "Seedance 2.0 Image to Video (1080p)": {
          "ref": "bytedance/seedance-2.0/image-to-video",
          "rate": 95,
          "res": "1080p",
      },
      "Seedance 2.0 Image to Video (4K)": {
          "ref": "bytedance/seedance-2.0/image-to-video",
          "rate": 168,
          "res": "4k",
      },
  }

  selected_v_model = st.selectbox(
      "Select Video Model & Resolution:", list(video_models.keys())
  )
  v_info = video_models[selected_v_model]

  aspect_ratio = st.selectbox(
      "Select Aspect Ratio / Video Size:",
      [
          "1080x1920 (Vertical / 9:16)",
          "1920x1080 (Landscape / 16:9)",
          "1080x1080 (Square / 1:1)",
      ],
  )

  if "1080x1920" in aspect_ratio:
    width, height = 1080, 1920
  elif "1920x1080" in aspect_ratio:
    width, height = 1920, 1080
  else:
    width, height = 1080, 1080

  v_prompt = st.text_area("Enter video prompt:")
  uploaded_v_img = st.file_uploader(
      "Upload Source / Reference Image/Video:",
      type=["jpg", "png", "jpeg", "mp4"],
  )

  duration = st.number_input(
      "Duration (Seconds):", min_value=1, max_value=60, value=5
  )
  cost = int(duration * v_info["rate"])

  st.info(
      f"💰 Rate per Second: **₹{v_info['rate']}** | Total Cost: **{cost}"
      f" Credits (₹{cost})**"
  )

  if st.button("Generate Video 🎬"):
    if not v_prompt.strip():
      st.warning("Please enter a prompt!")
    elif credits < cost:
      st.error("❌ Not enough credits! Please recharge.")
    else:
      with st.spinner("⏳ Generating video via fal.ai..."):
        try:
          inputs = {
              "prompt": v_prompt.strip(),
              "duration": duration,
              "resolution": v_info["res"],
              "width": width,
              "height": height,
          }
          if uploaded_v_img:
            img_url = fal_client.upload(
                uploaded_v_img.getvalue(), "image/jpeg"
            )
            inputs["image_url"] = img_url

          handler = fal_client.submit(v_info["ref"], arguments=inputs)
          result = handler.get()
          video_url = (
              result.get("video", {}).get("url")
              or result.get("video_url")
              or result[0]
          )

          st.video(video_url)
          deduct_credits(current_user, cost)
          st.success(
              f"✅ Video generated successfully & {cost} credits deducted!"
          )
        except Exception as e:
          st.error(f"Error: {e}")

# ==================== 2B. GEMINI OMNI 1.2 FLASH VIDEO ====================
elif ai_mode == "🎬 Gemini Omni Video":
  st.title("🎬 Gemini Omni 1.2 Flash Video Studio")
  st.info(
      "🎵 Generates videos with native audio (3s–15s) via Gemini Interactions"
      " API (`gemini-omni-1.2-flash`)."
  )

  omni_res_rates = {
      "360p": 6,
      "720p": 15,
      "1080p": 19,
      "4k": 35,
  }

  omni_prompt = st.text_area("Enter video prompt (scene, audio, action):")
  col1, col2, col3 = st.columns(3)
  with col1:
    omni_duration_sec = st.selectbox(
        "Duration:", list(range(3, 16)), index=2, format_func=lambda s: f"{s}s"
    )
  with col2:
    omni_res = st.selectbox(
        "Resolution:",
        list(omni_res_rates.keys()),
        index=1,
        format_func=lambda r: f"{r.upper()} (₹{omni_res_rates[r]}/sec)",
    )
  with col3:
    omni_ratio = st.selectbox("Aspect Ratio:", ["16:9", "9:16"], index=0)

  uploaded_omni_img = st.file_uploader(
      "Upload Reference / Starting Image (Optional):",
      type=["jpg", "png", "jpeg", "webp"],
  )

  rate_per_sec = omni_res_rates[omni_res]
  omni_cost = int(omni_duration_sec * rate_per_sec)

  # --- Billing Summary Box ---
  st.markdown("### 🧾 Billing Summary")
  b_col1, b_col2, b_col3 = st.columns(3)
  with b_col1:
    st.metric("Rate / Second", f"₹{rate_per_sec}")
  with b_col2:
    st.metric("Duration", f"{omni_duration_sec} sec")
  with b_col3:
    st.metric("Total Bill", f"₹{omni_cost} ({omni_cost} Credits)")

  if st.button("Generate Omni Video 🎬"):
    if not omni_prompt.strip():
      st.warning("Please enter a prompt!")
    elif credits < omni_cost:
      st.error(
          f"❌ Not enough credits! You need {omni_cost} Credits (₹{omni_cost}),"
          f" but you have {credits} Credits."
      )
    else:
      with st.spinner("⏳ Generating video with Gemini Omni 1.2 Flash..."):
        try:
          if uploaded_omni_img is not None:
            raw_img = uploaded_omni_img.getvalue()
            mime_type = uploaded_omni_img.type or "image/jpeg"
            img_b64 = base64.b64encode(raw_img).decode("utf-8")
            omni_input = [
                {"type": "image", "data": img_b64, "mime_type": mime_type},
                {"type": "text", "text": omni_prompt.strip()},
            ]
          else:
            omni_input = omni_prompt.strip()

          interaction = omni_client.interactions.create(
              model="gemini-omni-1.2-flash",
              input=omni_input,
              response_format={
                  "type": "video",
                  "duration": f"{omni_duration_sec}s",
                  "resolution": omni_res,
                  "aspect_ratio": omni_ratio,
              },
          )

          video_data = getattr(
              getattr(interaction, "output_video", None), "data", None
          )
          if not video_data:
            raise ValueError("No video data returned by gemini-omni-1.2-flash.")

          video_bytes = base64.b64decode(video_data)
          remaining_credits = deduct_credits(current_user, omni_cost)

          st.session_state.omni_video_bytes = video_bytes
          st.session_state.omni_last_bill = {
              "resolution": omni_res.upper(),
              "duration": omni_duration_sec,
              "rate": rate_per_sec,
              "total": omni_cost,
              "remaining": remaining_credits,
          }
          st.success(
              f"✅ Video generated! Billed ₹{omni_cost} ({omni_cost} Credits)."
              f" Remaining Credits: {remaining_credits}"
          )
        except Exception as e:
          st.error(f"Error: {e}")

  if st.session_state.omni_video_bytes is not None:
    st.subheader("Generated Video:")
    st.video(st.session_state.omni_video_bytes, format="video/mp4")
    if st.session_state.omni_last_bill:
      bill = st.session_state.omni_last_bill
      st.info(
          f"🧾 **Receipt:** {bill['resolution']} × {bill['duration']}s @ "
          f"₹{bill['rate']}/sec = **₹{bill['total']} ({bill['total']}"
          f" Credits)** | Balance: **{bill['remaining']} Credits**"
      )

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
      "Gemini 3.1 Flash TTS (₹10)": {
          "ref": "fal-ai/gemini-3.1-flash-tts",
          "rate": 10,
      }
  }

  selected_a_model = st.selectbox(
      "Select Audio Model:", list(audio_models.keys())
  )
  a_info = audio_models[selected_a_model]

  audio_text = st.text_area("Enter text for TTS:")
  cost = a_info["rate"]

  st.info(f"💰 Cost: **{cost} Credits (₹{cost})**")

  if st.button("Generate Audio 🔊"):
    if not audio_text.strip():
      st.warning("Please enter text!")
    elif credits < cost:
      st.error("❌ Not enough credits!")
    else:
      with st.spinner("⏳ Generating audio via fal.ai..."):
        try:
          arguments = {"text": audio_text.strip()}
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
      }
  }

  selected_3d = st.selectbox("Select 3D Model:", list(models_3d.keys()))
  t_info = models_3d[selected_3d]

  prompt_3d = st.text_input("Enter 3D prompt:")
  st.info(f"💰 Cost: **{t_info['cost']} Credits (₹{t_info['cost']})**")

  if st.button("Generate 3D Model 🧊"):
    if credits < t_info["cost"]:
      st.error("❌ Not enough credits!")
    else:
      with st.spinner("⏳ Generating 3D model via fal.ai..."):
        try:
          inputs = {"prompt": prompt_3d.strip() if prompt_3d else ""}
          handler = fal_client.submit(t_info["ref"], arguments=inputs)
          result = handler.get()
          st.success(
              f"✅ 3D Model generated successfully & {t_info['cost']} credits"
              " deducted!"
          )
          st.json(result)
        except Exception as e:
          st.error(f"Error: {e}")

# ==================== 6. REPLICATE AI STUDIO ====================
elif ai_mode == "🚀 Replicate AI Studio":
  st.title("🚀 Replicate AI Studio (Images & Videos)")
  st.info(
      "🎁 Generate high-quality images and videos using Replicate AI models."
  )

  replicate_models = {
      "FLUX 1.1 Pro (Text to Image)": {
          "ref": "black-forest-labs/flux-1.1-pro",
          "type": "image",
          "rate": 7,
      },
      "FLUX Dev (Text to Image)": {
          "ref": "black-forest-labs/flux-dev",
          "type": "image",
          "rate": 6,
      },
      "FLUX Schnell (Fastest Image Generation)": {
          "ref": "black-forest-labs/flux-schnell",
          "type": "image",
          "rate": 2,
      },
      "Ideogram AI v3 Quality": {
          "ref": "ideogram-ai/ideogram-v3-quality",
          "type": "image",
          "rate": 17,
      },
      "Recraft AI v3 (Text to Image)": {
          "ref": "recraft-ai/recraft-v3",
          "type": "image",
          "rate": 7,
      },
      "Wan 2.1 I2V (480p)": {
          "ref": "wavespeedai/wan-2.1-i2v-480p",
          "type": "video",
          "rate": 21,
      },
      "Wan 2.1 I2V (720p)": {
          "ref": "wavespeedai/wan-2.1-i2v-720p",
          "type": "video",
          "rate": 43,
      },
  }
