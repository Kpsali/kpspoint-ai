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

st.markdown(
    """
    <style>
        .stApp { background-color: #0e1117; color: #ffffff; }
        #MainMenu {visibility: hidden;}
        footer {visibility: hidden;}
        .kps-header {
            display: flex; align-items: center; padding: 10px 0px;
            border-bottom: 1px solid #30363d; margin-bottom: 20px;
        }
        .kps-logo { font-size: 24px; font-weight: bold; color: #4F8BF9; text-decoration: none; }
    </style>
""",
    unsafe_allow_html=True,
)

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
          {"email": email, "credits": 50}
      ).execute()
      return 50
  except Exception as e:
    return 50


def deduct_credits(email, amount):
  current_credits = get_user_credits(email)
  new_credits = current_credits - amount
  supabase.table("subscriptions").update({"credits": new_credits}).eq(
      "email", email
  ).execute()
  return new_credits


# --- Minimax Pricing & Model Mapping ---
def get_pricing_models():
  return {
      "1": {
          "name": "Minimax / h3-lite (480P)",
          "replicate_id": "minimax/h3-lite",
          "type": "per_second",
          "rate": 4.0,
          "desc": "480P Resolution",
      },
      "2": {
          "name": "Minimax / h3-lite (768P)",
          "replicate_id": "minimax/h3-lite",
          "type": "per_second",
          "rate": 3.6,
          "desc": "768P Resolution",
      },
      "3": {
          "name": "Minimax / h3-highspeed (768P)",
          "replicate_id": "minimax/h3-highspeed",
          "type": "per_second",
          "rate": 5.5,
          "desc": "768P Resolution",
      },
      "4": {
          "name": "Minimax / h3 (768P)",
          "replicate_id": "minimax/h3",
          "type": "per_second",
          "rate": 12.0,
          "desc": "768P Resolution",
      },
      "5": {
          "name": "Minimax / h3 (2K)",
          "replicate_id": "minimax/h3",
          "type": "per_second",
          "rate": 20.0,
          "desc": "2K Resolution",
      },
      "6": {
          "name": "Minimax / hailuo-2.3-fast (768P - 6s)",
          "replicate_id": "minimax/hailuo-2.3-fast",
          "type": "fixed_video",
          "rate": 25.0,
          "desc": "768P, 6 seconds",
      },
      "7": {
          "name": "Minimax / hailuo-2.3-fast (768P - 10s)",
          "replicate_id": "minimax/hailuo-2.3-fast",
          "type": "fixed_video",
          "rate": 40.0,
          "desc": "768P, 10 seconds",
      },
      "8": {
          "name": "Minimax / hailuo-2.3-fast (1080P - 6s)",
          "replicate_id": "minimax/hailuo-2.3-fast",
          "type": "fixed_video",
          "rate": 45.0,
          "desc": "1080P, 6 seconds",
      },
      "9": {
          "name": "Minimax / hailuo-2.3 (768P - 6s)",
          "replicate_id": "minimax/hailuo-2.3",
          "type": "fixed_video",
          "rate": 35.0,
          "desc": "768P, 6 seconds",
      },
      "10": {
          "name": "Minimax / hailuo-2.3 (768P - 10s)",
          "replicate_id": "minimax/hailuo-2.3",
          "type": "fixed_video",
          "rate": 62.0,
          "desc": "768P, 10 seconds",
      },
      "11": {
          "name": "Minimax / hailuo-2.3 (1080P - 6s)",
          "replicate_id": "minimax/hailuo-2.3",
          "type": "fixed_video",
          "rate": 55.0,
          "desc": "1080P, 6 seconds",
      },
      "12": {
          "name": "Minimax / hailuo-02-fast (512P - 6s)",
          "replicate_id": "minimax/hailuo-02-fast",
          "type": "fixed_video",
          "rate": 15.0,
          "desc": "512P, 6 seconds",
      },
      "13": {
          "name": "Minimax / hailuo-02-fast (512P - 10s)",
          "replicate_id": "minimax/hailuo-02-fast",
          "type": "fixed_video",
          "rate": 21.0,
          "desc": "512P, 10 seconds",
      },
      "14": {
          "name": "Minimax / hailuo-02 (512P - 6s)",
          "replicate_id": "minimax/hailuo-02",
          "type": "fixed_video",
          "rate": 16.0,
          "desc": "512P, 6 seconds",
      },
      "15": {
          "name": "Minimax / hailuo-02 (512P - 10s)",
          "replicate_id": "minimax/hailuo-02",
          "type": "fixed_video",
          "rate": 21.0,
          "desc": "512P, 10 seconds",
      },
      "16": {
          "name": "Minimax / hailuo-02 (768P - 6s)",
          "replicate_id": "minimax/hailuo-02",
          "type": "fixed_video",
          "rate": 33.0,
          "desc": "768P, 6 seconds",
      },
      "17": {
          "name": "Minimax / hailuo-02 (768P - 10s)",
          "replicate_id": "minimax/hailuo-02",
          "type": "fixed_video",
          "rate": 53.0,
          "desc": "768P, 10 seconds",
      },
      "18": {
          "name": "Minimax / hailuo-02 (1080P - 6s)",
          "replicate_id": "minimax/hailuo-02",
          "type": "fixed_video",
          "rate": 57.0,
          "desc": "1080P, 6 seconds",
      },
      "19": {
          "name": "Minimax / image-01",
          "replicate_id": "minimax/image-01",
          "type": "per_image",
          "rate": 2.0,
          "desc": "Per output image",
      },
      "20": {
          "name": "Minimax / video-01-director",
          "replicate_id": "minimax/video-01-director",
          "type": "fixed_video",
          "rate": 58.0,
          "desc": "Per output video",
      },
      "21": {
          "name": "Minimax / video-01-live",
          "replicate_id": "minimax/video-01-live",
          "type": "fixed_video",
          "rate": 58.0,
          "desc": "Per output video",
      },
      "22": {
          "name": "Minimax / video-01 (t2v / s2v)",
          "replicate_id": "minimax/video-01",
          "type": "fixed_video",
          "rate": 58.0,
          "desc": "Per output video",
      },
  }


# --- Session State for Email ---
if "user_email" not in st.session_state:
  st.session_state.user_email = ""

with st.sidebar:
  st.subheader("🔐 Login")
  email_input = st.text_input(
      "Enter email:", value=st.session_state.user_email
  )
  if st.button("Login 🚀"):
    if email_input:
      st.session_state.user_email = email_input.strip().lower()
      st.rerun()

  if st.session_state.user_email:
    user_email = st.session_state.user_email
    credits = get_user_credits(user_email)
    st.success(f"User: {user_email}")
    st.metric("💰 Credits (₹10 = 1 Credit)", credits)

if not st.session_state.user_email:
  st.warning("Please enter your email in the sidebar to continue.")
  st.stop()

# --- Main App ---
ai_mode = st.radio(
    "Choose Service:",
    ["💬 AI Chat", "🎥 Minimax Video & Billing Studio"],
    horizontal=True,
)
st.markdown("---")

if ai_mode == "💬 AI Chat":
  st.title("🤖 AI Assistant")
  user_msg = st.chat_input("Ask something...")
  if user_msg:
    with st.chat_message("user"):
      st.markdown(user_msg)
    with st.chat_message("assistant"):
      response = model.generate_content(user_msg)
      st.markdown(response.text)

elif ai_mode == "🎥 Minimax Video & Billing Studio":
  st.title("🎥 Minimax Video Generation & Billing Studio")

  pricing_models = get_pricing_models()
  model_options = {
      f"[{k}] {v['name']} ({v['rate']} INR)": k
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

  # Inputs for Generation
  prompt = st.text_input(
      "Enter Prompt / Instructions:",
      placeholder="e.g., Cinematic camera movement...",
  )
  uploaded_file = st.file_uploader(
      "Upload Reference Image / Video (Optional for s2v/i2v):",
      type=["jpg", "jpeg", "png", "mp4"],
  )

  if uploaded_file:
    st.write(f"📁 Attached file: {uploaded_file.name}")

  st.markdown("---")
  st.markdown(f"### **Total Bill Amount: ₹{total_amount:.2f} INR**")

  if st.button("Generate & Process 🚀"):
    if not prompt.strip():
      st.warning("Please enter a prompt!")
    else:
      required_credits = total_amount / 10  # ₹10 = 1 Credit
      current_credits = get_user_credits(st.session_state.user_email)

      if current_credits < required_credits:
        st.error(
            f"❌ Not enough credits! Required: {required_credits:.1f} Credits,"
            f" Available: {current_credits} Credits"
        )
      else:
        with st.spinner(
            f"⏳ Generating using {selected_model['name']}... Please wait..."
        ):
          try:
            input_data = {"prompt": prompt.strip()}
            if uploaded_file:
              with tempfile.NamedTemporaryFile(
                  delete=False, suffix=f".{uploaded_file.name.split('.')[-1]}"
              ) as tmp:
                tmp.write(uploaded_file.getvalue())
                tmp_path = tmp.name
              with open(tmp_path, "rb") as f:
                input_data["first_frame_image"] = (
                    f  # അല്ലെങ്കിൽ appropriate input field
                )

            # Replicate API call
            output = replicate.run(
                selected_model["replicate_id"], input=input_data
            )
            output_url = (
                str(output[0]) if isinstance(output, list) else str(output)
            )

            # Deduct Credits
            deduct_credits(st.session_state.user_email, required_credits)

            st.success("✅ Generated Successfully!")
            if "image" in selected_model["name"].lower():
              st.image(output_url, caption="Generated Output")
            else:
              st.video(output_url)

            # Print Invoice Summary
            st.markdown("---")
            st.markdown("### 🧾 KPSPOINT AI STUDIO - INVOICE")
            st.markdown(f"**Model Name:** {selected_model['name']}")
            st.markdown(f"**Details:** {selected_model['desc']}")
            st.markdown(f"**Quantity:** {quantity_desc}")
            st.markdown(f"**Rate:** {selected_model['rate']} INR")
            st.markdown(f"**Total Amount Paid:** ₹{total_amount:.2f} INR")
            st.markdown("=" * 40)
            st.success("Thank you for choosing KPSPOINT AI Studio!")

          except Exception as e:
            st.error(f"Generation Error: {e}")
