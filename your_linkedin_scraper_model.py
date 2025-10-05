import undetected_chromedriver as uc
from selenium.webdriver.common.by import By
from selenium.webdriver.support.ui import WebDriverWait
from selenium.webdriver.support import expected_conditions as EC
import pandas as pd
import time
import random
import os
import re
from datetime import datetime
import pytz
from reportlab.lib.pagesizes import letter, A4
from reportlab.platypus import SimpleDocTemplate, Paragraph, Spacer, PageBreak
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.lib.units import inch
from reportlab.lib.enums import TA_JUSTIFY, TA_LEFT

# ===== NEW: AI Model Imports =====
from transformers import AutoTokenizer, AutoModelForCausalLM
import torch

# ===== CONFIGURATION =====
# Choose your model (uncomment one):
MODEL_NAME = "Qwen/Qwen2.5-1.5B-Instruct"  # Recommended: Best balance
# MODEL_NAME = "microsoft/Phi-3.5-mini-instruct"  # Most accurate but slower
# MODEL_NAME = "Qwen/Qwen2.5-0.5B-Instruct"  # Fastest

ENABLE_AI_ANALYSIS = True  # Set to False to disable AI features


def clean_post_text(text, hashtags_str):
    """Remove hashtags and extra spaces from post text"""
    if text == "N/A":
        return text
    cleaned = re.sub(r'#\w+', '', text)
    cleaned = re.sub(r'\s+', ' ', cleaned)
    cleaned = cleaned.strip()
    return cleaned


def get_ist_time():
    """Get current time in IST with AM/PM format"""
    ist = pytz.timezone('Asia/Kolkata')
    now = datetime.now(ist)
    return now.strftime('%Y-%m-%d %I:%M:%S %p IST')


# ===== NEW: AI FUNCTIONS =====
def load_ai_model():
    """Load the AI model for post analysis"""
    if not ENABLE_AI_ANALYSIS:
        return None, None

    print(f"\n🤖 Loading AI model: {MODEL_NAME}")
    print("   (This may take a few minutes on first run...)")

    try:
        tokenizer = AutoTokenizer.from_pretrained(MODEL_NAME, trust_remote_code=True)
        model = AutoModelForCausalLM.from_pretrained(
            MODEL_NAME,
            torch_dtype=torch.float32,
            device_map="cpu",
            trust_remote_code=True,
            low_cpu_mem_usage=True
        )
        print("   ✓ AI model loaded successfully!\n")
        return model, tokenizer
    except Exception as e:
        print(f"   ✗ Error loading model: {e}")
        print("   → Continuing without AI features...")
        return None, None


def ask_llm(prompt, model, tokenizer, max_length=50):
    """Query the LLM and get a response"""
    if model is None or tokenizer is None:
        return "N/A"

    try:
        messages = [{"role": "user", "content": prompt}]
        text = tokenizer.apply_chat_template(
            messages,
            tokenize=False,
            add_generation_prompt=True
        )

        inputs = tokenizer(text, return_tensors="pt", truncation=True, max_length=2048)

        with torch.no_grad():
            outputs = model.generate(
                **inputs,
                max_new_tokens=max_length,
                temperature=0.1,
                do_sample=False,
                pad_token_id=tokenizer.eos_token_id
            )

        response = tokenizer.decode(outputs[0], skip_special_tokens=True)

        # Extract assistant's response
        if "<|assistant|>" in response:
            response = response.split("<|assistant|>")[-1].strip()
        elif "Assistant:" in response:
            response = response.split("Assistant:")[-1].strip()
        else:
            response = response[len(text):].strip()

        return response
    except Exception as e:
        return "N/A"


def is_hiring_post(post_text, model, tokenizer):
    """Check if post is about hiring/vacancy"""
    if not ENABLE_AI_ANALYSIS or post_text == "N/A" or len(post_text.strip()) < 10:
        # Fallback to keyword detection
        keywords = ['hiring', 'vacancy', 'job opening', 'we are looking', 'join our team',
                    'apply now', 'career opportunity', 'position available', 'recruitment']
        return "yes" if any(kw in post_text.lower() for kw in keywords) else "no"

    prompt = f"""Analyze this LinkedIn post and answer ONLY with 'yes' or 'no'.

Question: Is this a hiring post, job vacancy, or recruitment post?

Post: {post_text[:800]}

Answer (yes/no):"""

    response = ask_llm(prompt, model, tokenizer, max_length=10).lower().strip()

    if 'yes' in response[:10]:
        return "yes"
    elif 'no' in response[:10]:
        return "no"
    else:
        # Fallback
        keywords = ['hiring', 'vacancy', 'job opening', 'we are looking', 'join our team',
                    'apply now', 'career opportunity', 'position available']
        return "yes" if any(kw in post_text.lower() for kw in keywords) else "no"


def extract_email(post_text, model, tokenizer):
    """Extract email address from post"""
    if post_text == "N/A":
        return "N/A"

    # First try regex (faster)
    email_pattern = r'\b[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Z|a-z]{2,}\b'
    emails = re.findall(email_pattern, post_text)
    if emails:
        return emails[0]

    if not ENABLE_AI_ANALYSIS or model is None:
        return "N/A"

    # Try LLM if regex fails
    prompt = f"""Extract the email address from this LinkedIn post. 
If there is NO email, respond with 'none'.
If there is an email, respond with ONLY the email address.

Post: {post_text[:800]}

Email:"""

    response = ask_llm(prompt, model, tokenizer, max_length=50).strip()

    if '@' in response and '.' in response:
        found_emails = re.findall(email_pattern, response)
        return found_emails[0] if found_emails else "N/A"

    return "N/A"


def extract_phone(post_text, model, tokenizer):
    """Extract phone number from post"""
    if post_text == "N/A":
        return "N/A"

    # Try regex patterns first
    phone_patterns = [
        r'\+?\d{1,4}[-.\s]?\(?\d{1,4}\)?[-.\s]?\d{1,4}[-.\s]?\d{1,9}',
        r'\+91[-.\s]?\d{10}',
        r'\d{10}',
    ]

    for pattern in phone_patterns:
        phones = re.findall(pattern, post_text)
        phones = [p for p in phones if 10 <= len(re.sub(r'\D', '', p)) <= 15]
        if phones:
            return phones[0]

    if not ENABLE_AI_ANALYSIS or model is None:
        return "N/A"

    # Try LLM if regex fails
    prompt = f"""Extract the phone number from this LinkedIn post.
If there is NO phone number, respond with 'none'.
If there is a phone number, respond with ONLY the phone number.

Post: {post_text[:800]}

Phone:"""

    response = ask_llm(prompt, model, tokenizer, max_length=50).strip()
    digits = re.sub(r'\D', '', response)
    if 10 <= len(digits) <= 15:
        return response

    return "N/A"


def save_to_pdf(posts_data, pdf_filename='linkedin_posts_report.pdf'):
    """Save Author and Clean Post Text to PDF"""
    try:
        doc = SimpleDocTemplate(pdf_filename, pagesize=A4,
                                rightMargin=72, leftMargin=72,
                                topMargin=72, bottomMargin=18)
        story = []
        styles = getSampleStyleSheet()

        title_style = ParagraphStyle(
            'CustomTitle',
            parent=styles['Heading1'],
            fontSize=16,
            textColor='darkblue',
            spaceAfter=30,
            alignment=TA_LEFT
        )

        author_style = ParagraphStyle(
            'AuthorStyle',
            parent=styles['Heading2'],
            fontSize=12,
            textColor='darkgreen',
            spaceAfter=10,
            spaceBefore=20
        )

        post_style = ParagraphStyle(
            'PostStyle',
            parent=styles['BodyText'],
            fontSize=10,
            alignment=TA_JUSTIFY,
            spaceAfter=15,
            leading=14
        )

        # Count hiring posts
        hiring_count = sum(1 for p in posts_data if p.get('Hiring_Status') == 'Hiring')

        title = Paragraph(
            f"LinkedIn Posts Report<br/>"
            f"Total Posts: {len(posts_data)}<br/>"
            f"Hiring Posts: {hiring_count}<br/>"
            f"Generated: {get_ist_time()}",
            title_style
        )
        story.append(title)
        story.append(Spacer(1, 0.3 * inch))

        for idx, post in enumerate(posts_data, 1):
            author = post.get('Author', 'N/A')
            clean_text = post.get('Post_Text_Clean', 'N/A')
            hiring_status = post.get('Hiring_Status', 'N/A')
            email = post.get('Email', 'N/A')
            phone = post.get('Phone', 'N/A')

            # Escape special characters
            author = author.replace('&', '&amp;').replace('<', '&lt;').replace('>', '&gt;')
            clean_text = clean_text.replace('&', '&amp;').replace('<', '&lt;').replace('>', '&gt;')

            # Add post header with hiring status
            status_color = 'green' if hiring_status == 'Hiring' else 'gray'
            author_header = f"<b>Post #{idx} - {author}</b> <font color='{status_color}'>[{hiring_status}]</font>"
            if email != 'N/A':
                author_header += f"<br/><font size='9'>📧 {email}</font>"
            if phone != 'N/A':
                author_header += f"<br/><font size='9'>📱 {phone}</font>"

            author_para = Paragraph(author_header, author_style)
            story.append(author_para)

            post_para = Paragraph(clean_text, post_style)
            story.append(post_para)

            story.append(Spacer(1, 0.1 * inch))
            separator = Paragraph("_" * 100, styles['Normal'])
            story.append(separator)
            story.append(Spacer(1, 0.1 * inch))

        doc.build(story)
        print(f"✓ PDF report saved to: {pdf_filename}")
        return True

    except Exception as e:
        print(f"✗ Error creating PDF: {e}")
        return False


# ===== MAIN SCRIPT =====

# Load AI model once at startup
ai_model, ai_tokenizer = load_ai_model()

# Initialize Chrome driver
options = uc.ChromeOptions()
options.add_argument("--start-maximized")

print("Starting Chrome (undetected mode)...")
driver = uc.Chrome(options=options, version_main=None, use_subprocess=True)

# Files
posts_filename = 'linkedin_python_freelance_posts.xlsx'
hashtags_filename = 'linkedin_hashtags_unique.xlsx'
pdf_filename = 'linkedin_posts_report.pdf'

# Load existing data
if os.path.exists(posts_filename):
    existing_df = pd.read_excel(posts_filename)
    all_posts = existing_df.to_dict('records')
else:
    all_posts = []

if os.path.exists(hashtags_filename):
    hashtags_df = pd.read_excel(hashtags_filename)
    hashtags_dict = dict(zip(hashtags_df['Hashtag'], hashtags_df['Count']))
else:
    hashtags_dict = {}

try:
    print("Opening LinkedIn...")
    driver.get("https://www.linkedin.com")

    print("\n" + "=" * 60)
    print("SETUP INSTRUCTIONS:")
    print("=" * 60)
    print("1. Login to LinkedIn")
    print("2. Search for 'python freelance'")
    print("3. Click on 'Posts' tab")
    print("4. Come back here")
    print("=" * 60)
    input("\nPress Enter when ready...")

    while True:
        print("\n" + "=" * 60)
        print("📋 OPTIONS:")
        print("=" * 60)
        print("1. 📊 Count visible posts")
        print("2. 🔄 Auto-scroll to load more")
        print("3. 📥 Extract posts with AI analysis")
        print("4. 👋 Exit")
        print("=" * 60)

        choice = input("\nChoice (1/2/3/4): ").strip()

        if choice == "1":
            print("\n📊 COUNTING...")
            try:
                visible_posts = driver.find_elements(By.CSS_SELECTOR, "div.feed-shared-update-v2")
                print(f"✓ Visible posts: {len(visible_posts)}")
            except Exception as e:
                print(f"✗ Error: {e}")

        elif choice == "2":
            print("\n🔄 AUTO-SCROLLING (Ctrl+C to stop)")
            scroll_count = 0
            try:
                while True:
                    current_posts = driver.find_elements(By.CSS_SELECTOR, "div.feed-shared-update-v2")
                    posts_count_now = len(current_posts)

                    driver.execute_script("window.scrollTo(0, document.body.scrollHeight);")
                    scroll_count += 1
                    time.sleep(random.uniform(1.5, 4.0))

                    new_posts = driver.find_elements(By.CSS_SELECTOR, "div.feed-shared-update-v2")
                    new_count = len(new_posts)

                    if new_count > posts_count_now:
                        print(
                            f"Scroll #{scroll_count} - {posts_count_now} → {new_count} (+{new_count - posts_count_now})")
                    else:
                        print(f"Scroll #{scroll_count} - {new_count} (no new posts)")

            except KeyboardInterrupt:
                final_posts = driver.find_elements(By.CSS_SELECTOR, "div.feed-shared-update-v2")
                print(f"\n✓ Stopped! Total: {len(final_posts)}")

        elif choice == "3":
            print("\n📥 EXTRACTING WITH AI...")

            driver.execute_script("window.scrollTo(0, 0);")
            time.sleep(random.uniform(1.0, 2.5))

            existing_post_texts = set()
            for post_data in all_posts:
                if post_data.get('Post_Text'):
                    existing_post_texts.add(post_data['Post_Text'].strip().lower())

            posts = driver.find_elements(By.CSS_SELECTOR, "div.feed-shared-update-v2")
            print(f"Found {len(posts)} posts\n")

            duplicates_skipped = 0
            page_posts = []

            for idx, post in enumerate(posts, 1):
                try:
                    driver.execute_script("arguments[0].scrollIntoView(true);", post)
                    time.sleep(0.3)

                    # Expand "see more"
                    try:
                        see_more = post.find_elements(By.CSS_SELECTOR,
                                                      "button.feed-shared-inline-show-more-text__see-more-less-toggle")
                        if see_more:
                            driver.execute_script("arguments[0].click();", see_more[0])
                            time.sleep(0.5)
                    except:
                        pass

                    # Extract data (your existing code)
                    author = "N/A"
                    try:
                        author_elem = post.find_element(By.CSS_SELECTOR,
                                                        "span.update-components-actor__title span[dir='ltr']")
                        author = author_elem.text.strip()
                    except:
                        try:
                            link_elem = post.find_element(By.CSS_SELECTOR, ".update-components-actor__meta-link")
                            aria_label = link_elem.get_attribute("aria-label")
                            if "View:" in aria_label:
                                parts = aria_label.split("View:")[1].strip()
                                author = parts.split("Premium")[0].split("•")[0].strip()
                        except:
                            author = "N/A"

                    post_text = "N/A"
                    try:
                        post_text = post.find_element(By.CSS_SELECTOR,
                                                      "div.feed-shared-update-v2__description").text.strip()
                    except:
                        try:
                            post_text = post.find_element(By.CSS_SELECTOR,
                                                          "div.update-components-text").text.strip()
                        except:
                            post_text = "N/A"

                    if post_text != "N/A" and post_text.strip().lower() in existing_post_texts:
                        duplicates_skipped += 1
                        print(f"⊘ Post {idx} - Duplicate")
                        continue

                    post_time = "N/A"
                    try:
                        time_elem = post.find_element(By.CSS_SELECTOR,
                                                      "span.update-components-actor__sub-description span[aria-hidden='true']")
                        time_text = time_elem.text.strip()
                        post_time = time_text.split("•")[0].strip() if "•" in time_text else time_text
                    except:
                        post_time = "N/A"

                    try:
                        likes = post.find_element(By.CSS_SELECTOR,
                                                  "span.social-details-social-counts__reactions-count").text.strip()
                    except:
                        likes = "0"

                    try:
                        comments_elem = post.find_element(By.CSS_SELECTOR, "button[aria-label*='comment']")
                        comments = ''.join(filter(str.isdigit, comments_elem.text.strip())) or "0"
                    except:
                        comments = "0"

                    try:
                        reposts_elem = post.find_element(By.CSS_SELECTOR, "button[aria-label*='repost']")
                        reposts = ''.join(filter(str.isdigit, reposts_elem.text.strip())) or "0"
                    except:
                        reposts = "0"

                    try:
                        post_link = post.find_element(By.CSS_SELECTOR,
                                                      "a[data-control-name='view_article']").get_attribute('href')
                    except:
                        post_link = "N/A"

                    # Extract and process hashtags
                    hashtags = re.findall(r'#\w+', post_text)
                    hashtags_str = ', '.join(hashtags) if hashtags else ""
                    post_text_clean = clean_post_text(post_text, hashtags_str)

                    for tag in hashtags:
                        tag_lower = tag.lower()
                        hashtags_dict[tag_lower] = hashtags_dict.get(tag_lower, 0) + 1

                    # ===== AI ANALYSIS =====
                    print(f"  → Running AI analysis...")

                    is_hiring = is_hiring_post(post_text_clean, ai_model, ai_tokenizer)
                    hiring_status = "Hiring" if is_hiring == "yes" else "Not Hiring"

                    email = extract_email(post_text_clean, ai_model, ai_tokenizer)
                    phone = extract_phone(post_text_clean, ai_model, ai_tokenizer)

                    ai_info = f"  → {hiring_status}"
                    if email != "N/A":
                        ai_info += f" | 📧 {email}"
                    if phone != "N/A":
                        ai_info += f" | 📱 {phone}"
                    print(ai_info)
                    # ===== END AI =====

                    post_data = {
                        'Author': author,
                        'Post_Text': post_text,
                        'Post_Text_Clean': post_text_clean,
                        'Posted_Time': post_time,
                        'Likes': likes,
                        'Comments': comments,
                        'Reposts': reposts,
                        'Hashtags': hashtags_str,
                        'Post_Link': post_link,
                        'Hiring_Status': hiring_status,
                        'Email': email,
                        'Phone': phone,
                        'Extracted_At': get_ist_time()
                    }

                    page_posts.append(post_data)
                    existing_post_texts.add(post_text.strip().lower())
                    print(f"✓ Post {idx} - {author[:40]} - {post_time}")

                    time.sleep(random.uniform(0.8, 2.5))

                except Exception as e:
                    print(f"✗ Error post {idx}: {e}")
                    continue

            # Filter option
            print("\n" + "=" * 60)
            filter_choice = input("Save (all/hiring only)? [all]: ").strip().lower() or "all"

            if filter_choice == "hiring":
                page_posts = [p for p in page_posts if p.get('Hiring_Status') == 'Hiring']
                print(f"✓ Filtered to {len(page_posts)} hiring posts")

            all_posts.extend(page_posts)

            # Save
            if all_posts:
                df = pd.DataFrame(all_posts)
                df.to_excel(posts_filename, index=False)

                hiring_count = sum(1 for p in all_posts if p.get('Hiring_Status') == 'Hiring')
                print(f"\n✓ Saved {len(page_posts)} new ({len(all_posts)} total)")
                print(f"✓ Hiring posts: {hiring_count}")
                if duplicates_skipped > 0:
                    print(f"⊘ Skipped {duplicates_skipped} duplicates")
                print(f"✓ Excel: {posts_filename}")

                save_to_pdf(all_posts, pdf_filename)

            if hashtags_dict:
                hashtags_list = [{'Hashtag': tag, 'Count': count}
                                 for tag, count in sorted(hashtags_dict.items(), key=lambda x: x[1], reverse=True)]
                hashtags_df = pd.DataFrame(hashtags_list)
                hashtags_df.to_excel(hashtags_filename, index=False)
                print(f"✓ Hashtags: {hashtags_filename} ({len(hashtags_dict)} unique)")

        elif choice == "4":
            print("\n👋 Exiting...")
            break

        else:
            print("\n❌ Invalid choice!")

except KeyboardInterrupt:
    print("\n\n✓ Stopped by user")
    if all_posts:
        print(f"✓ Total posts: {len(all_posts)}")

except Exception as e:
    print(f"\n✗ Error: {e}")

finally:
    print("\nClosing browser...")
    try:
        driver.quit()
    except:
        pass
    print("Done!")