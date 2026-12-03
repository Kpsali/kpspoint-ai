import io
import os
import tempfile
import time
import google.generativeai as genai
from PIL import Image
import qrcode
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

# --- SYSTEM INSTRUCTION FOR PURE MALAYALAM ---
SYSTEM_INSTRUCTION = """
You are the AI assistant for KPSPOINT AI Studio. 
Rules:
1. Always reply in Pure Malayalam script (മലയാളം ലിപിയിൽ മാത്രം) if the user asks in Malayalam or Manglish.
2. If asked in English, reply in English.
3. Be helpful, precise, and polite.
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
      return response.data[0]["credits"]
    else:
      supabase.table("subscriptions").insert(
          {"email": email, "credits": 10}
      ).execute()
      return 10
  except Exception as e:
    st.error(f"Database Error: {e}")
    return None


def deduct_credits(email, amount):
  current_credits = get_user_credits(email)
  if current_credits is None:
    return 0
  new_credits = current_credits - amount
  supabase.table("subscriptions").update({"credits": new_credits}).eq(
      "email", email
  ).execute()
  return new_credits


# --- Minimax Pricing Data ---
def get_pricing_models():
  return {
      "1": {
          "name": "Minimax / h3-lite (480P)",
          "type": "per_second",
          "rate": 4.0,
          "desc": "480P Resolution",
      },
      "2": {
          "name": "Minimax / h3-lite (768P)",
          "type": "per_second",
          "rate": 3.6,
          "desc": "768P Resolution",
      },
      "3": {
          "name": "Minimax / h3-highspeed (768P)",
          "type": "per_second",
          "rate": 5.5,
          "desc": "768P Resolution",
      },
      "4": {
          "name": "Minimax / h3 (768P)",
          "type": "per_second",
          "rate": 12.0,
          "desc": "768P Resolution",
      },
      "5": {
          "name": "Minimax / h3 (2K)",
          "type": "per_second",
          "rate": 20.0,
          "desc": "2K Resolution",
      },
      "6": {
          "name": "Minimax / hailuo-2.3-fast (768P - 6s)",
          "type": "fixed_video",
          "rate": 25.0,
          "desc": "768P, 6 seconds",
      },
      "7": {
          "name": "Minimax / hailuo-2.3-fast (768P - 10s)",
          "type": "fixed_video",
          "rate": 40.0,
          "desc": "768P, 10 seconds",
      },
      "8": {
          "name": "Minimax / hailuo-2.3-fast (1080P - 6s)",
          "type": "fixed_video",
          "rate": 45.0,
          "desc": "1080P, 6 seconds",
      },
      "9": {
          "name": "Minimax / hailuo-2.3 (768P - 6s)",
          "type": "fixed_video",
          "rate": 35.0,
          "desc": "768P, 6 seconds",
      },
      "10": {
          "name": "Minimax / hailuo-2.3 (768P - 10s)",
          "type": "fixed_video",
          "rate": 62.0,
          "desc": "768P, 10 seconds",
      },
      "11": {
          "name": "Minimax / hailuo-2.3 (1080P - 6s)",
          "type": "fixed_video",
          "rate": 55.0,
          "desc": "1080P, 6 seconds",
      },
      "12": {
          "name": "Minimax / hailuo-02-fast (512P - 6s)",
          "type": "fixed_video",
          "rate": 15.0,
          "desc": "512P, 6 seconds",
      },
      "13": {
          "name": "Minimax / hailuo-02-fast (512P - 10s)",
          "type": "fixed_video",
          "rate": 21.0,
          "desc": "512P, 10 seconds",
      },
      "14": {
          "name": "Minimax / hailuo-02 (512P - 6s)",
          "type": "fixed_video",
          "rate": 16.0,
          "desc": "512P, 6 seconds",
      },
      "15": {
          "name": "Minimax / hailuo-02 (512P - 10s)",
          "type": "fixed_video",
          "rate": 21.0,
          "desc": "512P, 10 seconds",
      },
      "16": {
          "name": "Minimax / hailuo-02 (768P - 6s)",
          "type": "fixed_video",
          "rate": 33.0,
          "desc": "768P, 6 seconds",
      },
      "17": {
          "name": "Minimax / hailuo-02 (768P - 10s)",
          "type": "fixed_video",
          "rate": 53.0,
          "desc": "768P, 10 seconds",
      },
      "18": {
          "name": "Minimax / hailuo-02 (1080P - 6s)",
          "type": "fixed_video",
          "rate": 57.0,
          "desc": "1080P, 6 seconds",
      },
      "19": {
          "name": "Minimax / image-01",
          "type": "per_image",
          "rate": 2.0,
          "desc": "Per output image",
      },
      "20": {
          "name": "Minimax / video-01-director",
          "type": "fixed_video",
          "rate": 58.0,
          "desc": "Per output video",
      },
      "21": {
          "name": "Minimax / video-01-live",
          "type": "fixed_video",
          "rate": 58.0,
          "desc": "Per output video",
      },
      "22": {
          "name": "Minimax / video-01 (t2v / s2v)",
          "type": "fixed_video",
          "rate": 58.0,
          "desc": "Per output video",
      },
  }


# --- Session State for Email ---
if "user_email" not in st.session_state:
  st.session_state.user_email = ""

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
    custom_amount = st.number_input(
        "Enter amount in INR (Min ₹100):",
        min_value=100.0,
        step=10.0,
        value=100.0,
    )
    calculated_credits = int(custom_amount / 10)
    st.info(f"🎁 You will get: **{calculated_credits} Credits**")

    if st.button(f"Pay ₹{custom_amount} 🚀"):
      st.success(f"Payment gateway integration ready for ₹{custom_amount}")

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

# --- Mode Selection ---
ai_mode = st.radio(
    "Choose Service:",
    [
        "💬 AI Chat & Voice",
        "🎨 Replicate Text-to-Image",
        "🎥 Minimax Video & Billing Studio",
    ],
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
      st.markdown(message["content"])

  prompt = st.chat_input("Ask AI anything...")

  if prompt:
    st.session_state.messages.append({"role": "user", "content": prompt})
    with st.chat_message("user"):
      st.markdown(prompt)

    with st.chat_message("assistant"):
      with st.spinner("⏳ AI is thinking..."):
        try:
          response = st.session_state.chat_session.send_message(prompt)
          st.markdown(response.text)
          st.session_state.messages.append(
              {"role": "assistant", "content": response.text}
          )
        except Exception as e:
          st.error(f"Error: {e}")

# ==================== 2. REPLICATE TEXT-TO-IMAGE ====================
elif ai_mode == "🎨 Replicate Text-to-Image":
  st.title("🎨 Replicate Text-to-Image Generator")
  img_prompt = st.text_input("Enter image prompt:")

  if st.button("Generate Image 🖼️"):
    if img_prompt:
      with st.spinner("Generating..."):
        try:
          output = replicate.run(
              "black-forest-labs/flux-schnell",
              input={"prompt": img_prompt},
          )
          st.image(str(output[0]))
        except Exception as e:
          st.error(f"Error: {e}")

# ==================== 3. MINIMAX VIDEO & BILLING STUDIO ====================
elif ai_mode == "🎥 Minimax Video & Billing Studio":
  st.title("🎥 Minimax Pricing & Video Billing Calculator")
  st.write("Select your model and calculate the exact bill amount.")

  pricing_models = get_pricing_models()

  # Create dropdown for model selection
  model_options = {
      f"[{k}] {v['name']} ({v['rate']} INR / {v['type'].replace('_', ' ')})": k
      for k, v in pricing_models.items()
  }
  selected_option = st.selectbox("Select Minimax Model:", list(model_options.keys()))

  selected_key = model_options[selected_option]
  selected_model = pricing_models[selected_key]

  st.info(
      f"**Model:** {selected_model['name']}  \n**Details:**"
      f" {selected_model['desc']}  \n**Rate:** {selected_model['rate']} INR"
  )

  total_amount = 0.0
  quantity_desc = ""

  if selected_model["type"] == "per_second":
    seconds = st.number_input(
        "Enter output video duration (in seconds):",
        min_value=1.0,
        step=1.0,
        value=5.0,
    )
    total_amount = seconds * selected_model["rate"]
    quantity_desc = f"{seconds} seconds"

  elif selected_model["type"] == "fixed_video":
    count = st.number_input(
        "Enter number of output videos:", min_value=1, step=1, value=1
    )
    total_amount = count * selected_model["rate"]
    quantity_desc = f"{count} videos"

  elif selected_model["type"] == "per_image":
    images = st.number_input(
        "Enter number of images:", min_value=1, step=1, value=1
    )
    total_amount = images * selected_model["rate"]
    quantity_desc = f"{images} images"

  st.markdown("---")
  if st.button("Generate Invoice 🧾"):
    st.markdown("### 🧾 KPSPOINT AI STUDIO - INVOICE")
    st.markdown(f"**Model Name:** {selected_model['name']}")
    st.markdown(f"**Details:** {selected_model['desc']}")
    st.markdown(f"**Quantity:** {quantity_desc}")
    st.markdown(f"**Rate:** {selected_model['rate']} INR")
    st.markdown("---")
    st.markdown(f"### **Total Amount: ₹{total_amount:.2f} INR**")
    st.success("Thank you for choosing KPSPOINT AI Studio!")
