import io
import os
import tempfile
import time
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

# Custom CSS for Mobile Responsive & Fixed Chat Input Style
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
            margin-bottom: 20px;
        }
        .kps-logo {
            font-size: 24px;
            font-weight: bold;
            color: #4F8BF9;
            text-decoration: none;
        }

        @media screen and (max-width: 768px) {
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

# --- API Configuration ---
genai.configure(api_key=st.secrets["GEMINI_API_KEY"])
os.environ["REPLICATE_API_TOKEN"] = st.secrets["REPLICATE_API_TOKEN"]

# --- Supabase Configuration ---
url: str = st.secrets["SUPABASE_URL"]
key: str = st.secrets["SUPABASE_KEY"]
supabase: Client = create_client(url, key)

# --- SYSTEM INSTRUCTION FOR ENGLISH ---
SYSTEM_INSTRUCTION = """
You are the AI assistant for KPSPOINT AI Studio. 
Rules:
1. Always reply in English.
2. Be helpful, precise, and polite.
"""

model = genai.GenerativeModel(
    model_name="gemini-3.5-flash-lite", system_instruction=SYSTEM_INSTRUCTION
)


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
  new_credits = int(current_credits - amount)
  supabase.table("subscriptions").update({"credits": new_credits}).eq(
      "email", email
  ).execute()
  return new_credits


# --- Session State for Email ---
if "user_email" not in st.session_state:
  st.session_state.user_email = ""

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
        paid_amount = float(order_data.get("order_amount", 100))
        added_credits = int(paid_amount)

        current_credits = get_user_credits(return_email)
        if current_credits is not None:
          new_credits = int(current_credits + added_credits)
          supabase.table("subscriptions").update({"credits": new_credits}).eq(
              "email", return_email
          ).execute()
          st.success(
              f"🎉 Payment Successful! {added_credits} Credits (₹)"
              " added to your account."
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
      st.metric("💰 Your Credits (₹)", credits)

    st.markdown("---")
    st.subheader("💳 Add Balance")
    st.write("**Rate:** ₹1 = 1 Credit")

    custom_amount = st.number_input(
        "Enter amount in INR (Min ₹100):",
        min_value=100.0,
        step=10.0,
        value=100.0,
    )
    st.info(f"🎁 You will get: **{int(custom_amount)} Credits**")

    with st.form("payment_form"):
      pay_submitted = st.form_submit_button(
          f"Pay ₹{custom_amount} via UPI, Cards & NetBanking 🚀"
      )

      if pay_submitted:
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
            if payment_link:
              st.markdown(
                  f"""
                  <div style="text-align: center; margin-top: 10px;">
                      <a href="{payment_link}" target="_blank" style="background-color: #4F8BF9; color: white; padding: 10px 20px; text-decoration: none; border-radius: 5px; font-weight: bold; display: inline-block;">
                          👉 Click here to Pay ₹{custom_amount} 🚀
                      </a>
                  </div>
                  """,
                  unsafe_allow_html=True,
              )
          else:
            st.error(f"Payment Error: {response.text}")
        except Exception as e:
          st.error(f"Connection Error: {e}")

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
if credits <= 0:
  st.error("❌ Insufficient balance! Please recharge from the sidebar.")
  st.stop()

# --- Mode Selection ---
ai_mode = st.radio(
    "Choose Service:",
    ["💬 AI Chat & Voice", "🎬 MiniMax / Hailuo AI Models"],
    horizontal=True,
)

st.markdown("---")

# ==================== 1. AI CHAT & VOICE ====================
if ai_mode == "💬 AI Chat & Voice":
  st.title("🤖 AI Assistant & Voice Chat")

  if "messages" not in st.session_state:
    st.session_state.messages = []

  if "chat_session" not in st.session_state:
    st.session_state.chat_session = model.start_chat(history=[])

  for message in st.session_state.messages:
    with st.chat_message(message["role"]):
      if message["role"] == "user" and message.get("is_audio"):
        st.audio(message["content"])
      else:
        st.markdown(message["content"])

  prompt = st.chat_input("Ask AI anything...")
  if prompt:
    st.session_state.messages.append(
        {"role": "user", "content": prompt, "is_audio": False}
    )
    with st.chat_message("user"):
      st.markdown(prompt)

    with st.chat_message("assistant"):
      with st.spinner("⏳ AI is thinking..."):
        try:
          response = st.session_state.chat_session.send_message(prompt)
          st.markdown(response.text)
          st.session_state.messages.append({
              "role": "assistant",
              "content": response.text,
              "is_audio": False,
          })
        except Exception as e:
          st.error(f"Error: {e}")

# ==================== 2. MINIMAX / HAILUO AI MODELS ====================
elif ai_mode == "🎬 MiniMax / Hailuo AI Models":
  st.title("🎬 MiniMax & Hailuo Video / Image Studio")

  pricing_data = {
      "MiniMax/H3-Lite (480P)": {
          "type": "video",
          "rate": 4.0,
          "ref": "minimax/h3-lite",
      },
      "MiniMax/H3-Lite (768P)": {
          "type": "video",
          "rate": 3.6,
          "ref": "minimax/h3-lite",
      },
      "MiniMax/H3-Highspeed (768P)": {
          "type": "video",
          "rate": 5.5,
          "ref": "minimax/h3-highspeed",
      },
      "MiniMax/H3 (768P)": {"type": "video", "rate": 12.0, "ref": "minimax/h3"},
      "MiniMax/2K Output": {
          "type": "video",
          "rate": 20.0,
          "ref": "minimax/video-01",
      },
      "Hailuo-2.3-Fast (768P)": {
          "type": "video",
          "rate": 6.25,
          "ref": "minimax/hailuo-2.3-fast",
      },
      "Hailuo-2.3 (768P)": {
          "type": "video",
          "rate": 6.35,
          "ref": "minimax/hailuo-2.3",
      },
      "Hailuo-02-Fast (512P)": {
          "type": "video",
          "rate": 6.15,
          "ref": "minimax/hailuo-02-fast",
      },
      "Hailuo-02 (512P)": {
          "type": "video",
          "rate": 6.16,
          "ref": "minimax/hailuo-02",
      },
      "MiniMax/Image-01 (Per Image)": {
          "type": "image",
          "rate": 2.0,
          "ref": "minimax/image-01",
      },
      "MiniMax/Video-01-Director": {
          "type": "fixed",
          "rate": 58.0,
          "ref": "minimax/video-01-director",
      },
      "MiniMax/Video-01-Live": {
          "type": "fixed",
          "rate": 58.0,
          "ref": "minimax/video-01-live",
      },
      "MiniMax/Video-01 (T2V)": {
          "type": "fixed",
          "rate": 58.0,
          "ref": "minimax/video-01",
      },
  }

  selected_model = st.selectbox(
      "Select your AI Model:", list(pricing_data.keys())
  )
  model_info = pricing_data[selected_model]

  prompt = st.text_area(
      "Enter Prompt:", "A cinematic drone shot over the mountains..."
  )

  total_cost = 0
  duration = 1
  count = 1

  if model_info["type"] == "video":
    st.info(f"Rate: ₹{model_info['rate']} / second")
    duration = int(
        st.number_input(
            "Video Duration (in seconds):",
            min_value=1,
            max_value=300,
            value=5,
            step=1,
        )
    )
    total_cost = duration * model_info["rate"]

  elif model_info["type"] == "image":
    st.info(f"Rate: ₹{model_info['rate']} / image")
    count = int(
        st.number_input(
            "Number of Images:", min_value=1, max_value=50, value=1, step=1
        )
    )
    total_cost = count * model_info["rate"]

  elif model_info["type"] == "fixed":
    st.info(f"Rate: Fixed Rate ₹{model_info['rate']} / output")
    count = int(
        st.number_input("Count:", min_value=1, max_value=10, value=1, step=1)
    )
    total_cost = count * model_info["rate"]

  st.markdown("---")
  st.subheader(f"💳 Total Cost: ₹ {total_cost:.2f}")

  if st.button("🚀 Generate & Get Output"):
    if credits < total_cost:
      st.error(
          f"❌ Insufficient balance! (Available: ₹{credits}, Required:"
          f" ₹{total_cost})"
      )
    elif not prompt.strip():
      st.warning("Please enter a prompt!")
    else:
      with st.spinner("⏳ Generating AI output via Replicate API..."):
        try:
          input_data = {"prompt": prompt.strip()}
          if model_info["type"] == "video":
            input_data["duration"] = int(duration)

          output = replicate.run(model_info["ref"], input=input_data)

          deduct_credits(current_user, total_cost)
          st.success(
              f"✅ Generated successfully! ₹{total_cost:.2f} deducted from your"
              " account."
          )

          output_url = (
              str(output[0]) if isinstance(output, list) else str(output)
          )
          if model_info["type"] == "image":
            st.image(output_url, caption="Generated Image")
          else:
            st.video(output_url)

        except Exception as e:
          st.error(f"Replicate API Error: {e}")
