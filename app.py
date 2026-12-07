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
            bottom: 10px !important;
            right: 16px !important;
            z-index: 999999 !important;
            background-color: #161b22 !important;
            border: 1px solid #30363d !important;
            border-radius: 10px !important;
        }

        .main .block-container {
            padding-bottom: 200px !important;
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
                padding-bottom: 130px !important;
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


def save_chat_message(email, role, content):
  if not email or not content:
    return
  try:
    supabase.table("chat_history").insert(
        {"email": email, "role": role, "content": content}
    ).execute()
  except Exception:
    pass


def load_chat_history(email):
  if not email:
    return []
  try:
    res = (
        supabase.table("chat_history")
        .select("role, content")
        .eq("email", email)
        .order("id", desc=False)
        .limit(40)
        .execute()
    )
    return [
        {
            "role": row["role"],
            "content": row["content"],
            "image": None,
            "audio": None,
        }
        for row in (res.data or [])
    ]
  except Exception:
    return []


# --- Session State Initialization ---
if "user_email" not in st.session_state:
  st.session_state.user_email = ""
if "chat_counter" not in st.session_state:
  st.session_state.chat_counter = 0
if "messages" not in st.session_state:
  st.session_state.messages = []
if "chat_loaded_for" not in st.session_state:
  st.session_state.chat_loaded_for = ""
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
        st.session_state.chat_loaded_for = ""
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
      st.session_state.chat_loaded_for = ""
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

if st.session_state.chat_loaded_for != current_user:
  st.session_state.messages = load_chat_history(current_user)
  st.session_state.chat_loaded_for = current_user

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

    omni_rates = {"360p": 6, "720p": 15, "1080p": 19, "4k": 35}
    preview_cost = int(u_duration * omni_rates[u_res])
    st.caption(
        f"Omni Bill Preview: ₹{omni_rates[u_res]}/sec × {u_duration}s ="
        f" **₹{preview_cost} ({preview_cost} Credits)**"
    )

  if send_pop_voice and pop_audio is not None:
    audio_bytes = pop_audio.getvalue()
    audio_mime = pop_audio.type or "audio/wav"
    if credits < 1:
      st.error("❌ Not enough credits!")
    else:
      with st.spinner("🎙️ Listening and replying..."):
        try:
          user_voice_label = "🎙️ Voice Message"
          st.session_state.messages.append({
              "role": "user",
              "content": user_voice_label,
              "image": None,
              "audio": audio_bytes,
          })
          save_chat_message(current_user, "user", user_voice_label)

          resp = model.generate_content([
              {"mime_type": audio_mime, "data": audio_bytes},
              (
                  "Listen to this voice message and reply clearly in the same"
                  " language."
              ),
          ])
          st.session_state.messages.append({
              "role": "assistant",
              "content": resp.text,
              "image": None,
              "audio": None,
          })
          save_chat_message(current_user, "assistant", resp.text)

          st.session_state.chat_counter += 1
          if st.session_state.chat_counter >= 10:
            deduct_credits(current_user, 1)
            st.session_state.chat_counter = 0
          st.rerun()
        except Exception as e:
          st.error(f"Error: {e}")

  # Single Typing / Chat Input Bar
  unified_prompt = st.chat_input("Type message, or use /omni, /fal, /rep...")

  if unified_prompt and unified_prompt.strip():
    raw_text = unified_prompt.strip()
    img_bytes = pop_img.getvalue() if pop_img is not None else None
    img_mime = (pop_img.type or "image/jpeg") if pop_img is not None else None
    audio_bytes = pop_audio.getvalue() if pop_audio is not None else None
    audio_mime = (pop_audio.type or "audio/wav") if pop_audio is not None else None

    # Route based on prefix
    if raw_text.lower().startswith("/omni"):
      prompt_body = raw_text[5:].strip()
      if not prompt_body:
        prompt_body = (
            "Animate this image smoothly with realistic motion and natural"
            " sound."
            if img_bytes
            else "Create a cinematic video scene with natural sound."
        )

      omni_rates = {"360p": 6, "720p": 15, "1080p": 19, "4k": 35}
      rate_sec = omni_rates[u_res]
      cost = int(u_duration * rate_sec)

      if credits < cost:
        st.error(
            f"❌ Need {cost} Credits (₹{cost}) for {u_res} ({u_duration}s), you"
            f" have {credits}."
        )
      else:
        with st.spinner("🎬 Generating Gemini Omni Video..."):
          try:
            if img_bytes:
              omni_in = [
                  {
                      "type": "image",
                      "data": base64.b64encode(img_bytes).decode("utf-8"),
                      "mime_type": img_mime,
                  },
                  {"type": "text", "text": prompt_body},
              ]
            else:
              omni_in = prompt_body

            inter = omni_client.interactions.create(
                model="gemini-omni-1.2-flash",
                input=omni_in,
                response_format={
                    "type": "video",
                    "duration": f"{u_duration}s",
                    "resolution": u_res,
                    "aspect_ratio": u_ratio,
                },
            )
            v_data = getattr(getattr(inter, "output_video", None), "data", None)
            if not v_data:
              raise ValueError(
                  "No video data returned by gemini-omni-1.2-flash."
              )

            v_bytes = base64.b64decode(v_data)
            remaining = deduct_credits(current_user, cost)
            st.session_state.omni_video_bytes = v_bytes
            st.session_state.omni_last_bill = {
                "resolution": u_res.upper(),
                "duration": u_duration,
                "rate": rate_sec,
                "total": cost,
                "remaining": remaining,
            }
            st.rerun()
          except Exception as e:
            st.error(f"Error: {e}")

    elif raw_text.lower().startswith("/fal"):
      prompt_body = raw_text[4:].strip()
      cost = 1
      if not prompt_body:
        st.warning("Please enter a prompt after `/fal`!")
      elif credits < cost:
        st.error("❌ Not enough credits!")
      else:
        with st.spinner("🎨 Generating via fal.ai FLUX Schnell..."):
          try:
            args = {"prompt": prompt_body}
            if img_bytes:
              args["image_url"] = fal_client.upload(img_bytes, img_mime)
            handler = fal_client.submit("fal-ai/flux/schnell", arguments=args)
            res = handler.get()
            url = (
                res.get("images", [{}])[0].get("url")
                or res.get("image", {}).get("url")
                or res[0]
            )
            deduct_credits(current_user, cost)
            st.image(url)
            st.success(f"✅ fal.ai result ready! Deducted {cost} Credits.")
          except Exception as e:
            st.error(f"Error: {e}")

    elif raw_text.lower().startswith("/rep"):
      prompt_body = raw_text[4:].strip()
      cost = 2
      if not prompt_body:
        st.warning("Please enter a prompt after `/rep`!")
      elif credits < cost:
        st.error("❌ Not enough credits!")
      else:
        with st.spinner("🚀 Generating via Replicate FLUX Schnell..."):
          try:
            out = replicate.run(
                "black-forest-labs/flux-schnell", input={"prompt": prompt_body}
            )
            url = out[0] if isinstance(out, list) else out
            st.session_state.replicate_result = url
            deduct_credits(current_user, cost)
            st.rerun()
          except Exception as e:
            st.error(f"Error: {e}")

    else:
      # Default: AI Chat (Text + optional Image + optional Voice)
      if credits < 1:
        st.error("❌ Not enough credits!")
      else:
        with st.spinner("🤖 Thinking..."):
          try:
            st.session_state.messages.append({
                "role": "user",
                "content": raw_text,
                "image": img_bytes,
                "audio": audio_bytes,
            })
            save_chat_message(current_user, "user", raw_text)

            if img_bytes:
              pil_img = Image.open(io.BytesIO(img_bytes))
              resp = model.generate_content([pil_img, raw_text])
            elif audio_bytes:
              resp = model.generate_content([
                  {"mime_type": audio_mime, "data": audio_bytes},
                  raw_text,
              ])
            else:
              resp = st.session_state.chat_session.send_message(raw_text)

            st.session_state.messages.append({
                "role": "assistant",
                "content": resp.text,
                "image": None,
                "audio": None,
            })
            save_chat_message(current_user, "assistant", resp.text)

            st.session_state.chat_counter += 1
            if st.session_state.chat_counter >= 10:
              deduct_credits(current_user, 1)
              st.session_state.chat_counter = 0

            st.rerun()
          except Exception as e:
            st.error(f"Error: {e}")

# ==================== GEMINI OMNI (VIDEO) DEDICATED VIEW ====================
elif ai_mode == "🎬 Gemini Omni (Video)":
  st.title("🎬 Gemini Omni (Video) Studio")
  st.info(
      "🎵 Native Audio + Video (3s–15s) via `gemini-omni-1.2-flash` | Text & Image"
      " to Video"
  )

  omni_res_rates = {"360p": 6, "720p": 15, "1080p": 19, "4k": 35}
  omni_prompt = st.text_area("Enter video prompt:")
  c1, c2, c3 = st.columns(3)
  with c1:
    dur_s = st.selectbox(
        "Duration:", list(range(3, 16)), index=2, format_func=lambda s: f"{s}s"
    )
  with c2:
    res_s = st.selectbox(
        "Resolution:",
        list(omni_res_rates.keys()),
        index=1,
        format_func=lambda r: f"{r.upper()} (₹{omni_res_rates[r]}/sec)",
    )
  with c3:
    ratio_s = st.selectbox("Aspect Ratio:", ["16:9", "9:16"], index=0)

  img_s = st.file_uploader(
      "Upload Reference Image (Optional for Image-to-Video):",
      type=["jpg", "png", "jpeg", "webp"],
  )

  rate_val = omni_res_rates[res_s]
  total_bill = int(dur_s * rate_val)

  b1, b2, b3 = st.columns(3)
  with b1:
    st.metric("Rate / Sec", f"₹{rate_val}")
  with b2:
    st.metric("Duration", f"{dur_s}s")
  with b3:
    st.metric("Total Bill", f"₹{total_bill} ({total_bill} Credits)")

  if st.button("Generate Omni Video 🎬"):
    if not omni_prompt.strip():
      st.warning("Please enter a prompt!")
    elif credits < total_bill:
      st.error(f"❌ Need {total_bill} Credits, you have {credits}.")
    else:
      with st.spinner("⏳ Generating video with Gemini Omni 1.2 Flash..."):
        try:
          if img_s is not None:
            raw_b = img_s.getvalue()
            mime_t = img_s.type or "image/jpeg"
            b64_s = base64.b64encode(raw_b).decode("utf-8")
            in_payload = [
                {"type": "image", "data": b64_s, "mime_type": mime_t},
                {"type": "text", "text": omni_prompt.strip()},
            ]
          else:
            in_payload = omni_prompt.strip()

          inter = omni_client.interactions.create(
              model="gemini-omni-1.2-flash",
              input=in_payload,
              response_format={
                  "type": "video",
                  "duration": f"{dur_s}s",
                  "resolution": res_s,
                  "aspect_ratio": ratio_s,
              },
          )
          v_d = getattr(getattr(inter, "output_video", None), "data", None)
          if not v_d:
            raise ValueError("No video data returned.")
          v_bytes = base64.b64decode(v_d)
          rem = deduct_credits(current_user, total_bill)
          st.session_state.omni_video_bytes = v_bytes
          st.session_state.omni_last_bill = {
              "resolution": res_s.upper(),
              "duration": dur_s,
              "rate": rate_val,
              "total": total_bill,
              "remaining": rem,
          }
          st.success(f"✅ Generated! Billed ₹{total_bill} ({total_bill} Credits).")
        except Exception as e:
          st.error(f"Error: {e}")

  if st.session_state.omni_video_bytes is not None:
    st.video(st.session_state.omni_video_bytes, format="video/mp4")

# ==================== fal.ai VIDEO STUDIO ====================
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
  width, height = (1920, 1080) if "1920x1080" in aspect_ratio else (1080, 1920)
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
      st.error("❌ Not enough credits!")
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
            inputs["image_url"] = fal_client.upload(
                uploaded_v_img.getvalue(), "image/jpeg"
            )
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

# ==================== fal.ai IMAGE STUDIO ====================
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

# ==================== fal.ai AUDIO STUDIO ====================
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
          handler = fal_client.submit(
              a_info["ref"], arguments={"text": audio_text.strip()}
          )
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

# ==================== fal.ai 3D STUDIO ====================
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
          handler = fal_client.submit(
              t_info["ref"],
              arguments={"prompt": prompt_3d.strip() if prompt_3d else ""},
          )
          result = handler.get()
          st.success(f"✅ 3D Model generated & {t_info['cost']} credits deducted!")
          st.json(result)
        except Exception as e:
          st.error(f"Error: {e}")

# ==================== REPLICATE AI STUDIO ====================
elif ai_mode == "🚀 Replicate AI Studio":
  st.title("🚀 Replicate AI Studio (Images & Videos)")
  replicate_models = {
      "black-forest-labs/flux-1.1-pro (Text to Image)": {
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
  selected_rep_model = st.selectbox(
      "Select Replicate Model:", list(replicate_models.keys())
  )
  rep_info = replicate_models[selected_rep_model]
  rep_prompt = st.text_area("Enter prompt:")

  if rep_info["type"] == "image":
    cost = rep_info["rate"]
    st.info(f"💰 Cost: **{cost} Credits (₹{cost} per image)**")
    if st.button("Generate Image via Replicate 🎨"):
      if not rep_prompt.strip():
        st.warning("Please enter a prompt!")
      elif credits < cost:
        st.error("❌ Not enough credits!")
      else:
        with st.spinner("⏳ Generating image via Replicate..."):
          try:
            out = replicate.run(
                rep_info["ref"], input={"prompt": rep_prompt.strip()}
            )
            url = out[0] if isinstance(out, list) else out
            st.session_state.replicate_result = url
            deduct_credits(current_user, cost)
            st.success(f"✅ Image generated & {cost} credits deducted!")
          except Exception as e:
            st.error(f"Error: {e}")

  elif rep_info["type"] == "video":
    duration = st.number_input(
        "Duration (Seconds):", min_value=1, max_value=30, value=5
    )
    uploaded_rep_img = st.file_uploader(
        "Upload Source Image for I2V:", type=["jpg", "png", "jpeg"]
    )
    cost = int(duration * rep_info["rate"])
    st.info(
        f"💰 Rate per Second: **₹{rep_info['rate']}** | Total Cost: **{cost}"
        f" Credits (₹{cost})**"
    )
    if st.button("Generate Video via Replicate 🎬"):
      if not rep_prompt.strip():
        st.warning("Please enter a prompt!")
      elif not uploaded_rep_img:
        st.warning("Please upload a source image for Image-to-Video!")
      elif credits < cost:
        st.error("❌ Not enough credits!")
      else:
        with st.spinner("⏳ Generating video via Replicate..."):
          try:
            out = replicate.run(
                rep_info["ref"],
                input={"prompt": rep_prompt.strip(), "image": uploaded_rep_img},
            )
            url = out[0] if isinstance(out, list) else out
            st.session_state.replicate_result = url
            deduct_credits(current_user, cost)
            st.success(f"✅ Video generated & {cost} credits deducted!")
          except Exception as e:
            st.error(f"Error: {e}")

  if st.session_state.replicate_result is not None:
    st.subheader("Result:")
    if rep_info["type"] == "image":
      st.image(st.session_state.replicate_result)
    elif rep_info["type"] == "video":
      st.video(st.session_state.replicate_result)
