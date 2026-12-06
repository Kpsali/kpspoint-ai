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

# Custom CSS for Mobile Responsive, Fixed Chat Input, Fixed Popover & Sticky Navbar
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

        /* --- TYPING BAR SIZE UNCHANGED; POPOVER SITS CLEANLY ABOVE IT --- */
        div[data-testid="stPopover"] {
            position: fixed !important;
            bottom: 68px !important;
            right: 16px !important;
            z-index: 999999 !important;
            background-color: #161b22 !important;
            border: 1px solid #30363d !important;
            border-radius: 10px !important;
        }

        .main .block-container {
            padding-bottom: 130px !important;
        }

        @media screen and (max-width: 768px) {
            .main div.row-widget.stRadio {
                top: 2.5rem;
                overflow-x: auto;
            }
            div[data-testid="stPopover"] {
                bottom: 64px !important;
                right: 10px !important;
            }
            div[data-testid="stPopover"] > div > button {
                padding: 4px 10px !important;
                font-size: 16px !important;
            }
            .main .block-container {
                padding-bottom: 135px !important;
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
if "messages" not in st.session_state:
  st.session_state.messages = []
if "chat_session" not in st.session_state:
  st.session_state.chat_session = model.start_chat(history=[])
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

# --- Sticky Mode / Info Bar ---
ai_mode = st.radio(
    "Choose Service Category:",
    [
        "⚡ Unified Command Studio",
        "🎬 Gemini Omni (Video)",
        "🎥 fal.ai Video Studio",
        "🎨 fal.ai Image Studio",
        "🔊 fal.ai Audio Studio",
        "🧊 fal.ai 3D Studio",
        "🚀 Replicate AI Studio",
    ],
    horizontal=True,
)

st.markdown("---")

# ==================== UNIFIED STUDIO BAR (CHAT + OMNI + FAL + REPLICATE) ====================
if ai_mode == "⚡ Unified Command Studio":
  st.markdown("### ⚡ KPSPOINT Unified Command Bar")
  st.caption(
      "Tip: Start prompt with `/omni` (Video), `/fal` (Image), `/rep`"
      " (Image), or normal text for **AI Chat**. Attach image/voice via `📎`."
  )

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

  if st.session_state.omni_video_bytes is not None:
    st.subheader("🎬 Latest Gemini Omni Video")
    st.video(st.session_state.omni_video_bytes, format="video/mp4")
    if st.session_state.omni_last_bill:
      bill = st.session_state.omni_last_bill
      st.info(
          f"🧾 **Receipt:** {bill['resolution']} × {bill['duration']}s @ "
          f"₹{bill['rate']}/sec = **₹{bill['total']} ({bill['total']}"
          f" Credits)** | Balance: **{bill['remaining']} Credits**"
      )

  if st.session_state.replicate_result is not None:
    st.subheader("🚀 Latest Generated Media")
    st.image(st.session_state.replicate_result)

  # Attachment Popover (Fixed above chat input via CSS)
  with st.popover("📎 Attach Image / Voice"):
    pop_img = st.file_uploader(
        "Upload Image (for Chat / Omni / fal / Replicate):",
        type=["jpg", "png", "jpeg", "webp"],
        key="unified_img_uploader",
    )
    if pop_img is not None:
      st.image(pop_img, caption="Attached Image", width=180)

    pop_audio = st.audio_input("Record Voice:", key="unified_audio_input")
    send_pop_voice = False
    if pop_audio is not None:
      st.audio(pop_audio)
      send_pop_voice = st.button("🎙️ Send Voice", key="btn_pop_send_voice")

    st.markdown("**Gemini Omni Video Settings:**")
    col_o1, col_o2, col_o3 = st.columns(3)
    with col_o1:
      u_duration = st.selectbox(
          "Omni Sec:", [3, 5, 8, 10, 15], index=1, key="u_dur"
      )
    with col_o2:
      u_res = st.selectbox(
          "Omni Res:", ["360p", "720p", "1080p", "4k"], index=1, key="u_res"
      )
    with col_o3:
      u_ratio = st.selectbox("Ratio:", ["16:9", "9:16"], index=0, key="u_ratio")

    omni_rates =
