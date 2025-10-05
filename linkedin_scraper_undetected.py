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


def clean_post_text(text, hashtags_str):
    """Remove hashtags and extra spaces from post text"""
    if text == "N/A":
        return text

    # Remove all hashtags
    cleaned = re.sub(r'#\w+', '', text)

    # Remove extra spaces and newlines
    cleaned = re.sub(r'\s+', ' ', cleaned)

    # Strip leading/trailing spaces
    cleaned = cleaned.strip()

    return cleaned


def get_ist_time():
    """Get current time in IST with AM/PM format"""
    ist = pytz.timezone('Asia/Kolkata')
    now = datetime.now(ist)
    return now.strftime('%Y-%m-%d %I:%M:%S %p IST')


def save_to_pdf(posts_data, pdf_filename='linkedin_posts_report.pdf'):
    """Save Author and Clean Post Text to PDF"""
    try:
        doc = SimpleDocTemplate(pdf_filename, pagesize=A4,
                                rightMargin=72, leftMargin=72,
                                topMargin=72, bottomMargin=18)

        # Container for PDF elements
        story = []

        # Define styles
        styles = getSampleStyleSheet()

        # Custom styles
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

        # Add title
        title = Paragraph(f"LinkedIn Posts Report<br/>Total Posts: {len(posts_data)}<br/>Generated: {get_ist_time()}",
                          title_style)
        story.append(title)
        story.append(Spacer(1, 0.3 * inch))

        # Add each post
        for idx, post in enumerate(posts_data, 1):
            author = post.get('Author', 'N/A')
            clean_text = post.get('Post_Text_Clean', 'N/A')

            # Escape special characters for PDF
            author = author.replace('&', '&amp;').replace('<', '&lt;').replace('>', '&gt;')
            clean_text = clean_text.replace('&', '&amp;').replace('<', '&lt;').replace('>', '&gt;')

            # Add post number and author
            author_para = Paragraph(f"<b>Post #{idx} - {author}</b>", author_style)
            story.append(author_para)

            # Add post content
            post_para = Paragraph(clean_text, post_style)
            story.append(post_para)

            # Add separator line
            story.append(Spacer(1, 0.1 * inch))
            separator = Paragraph("_" * 100, styles['Normal'])
            story.append(separator)
            story.append(Spacer(1, 0.1 * inch))

        # Build PDF
        doc.build(story)
        print(f"✓ PDF report saved to: {pdf_filename}")
        return True

    except Exception as e:
        print(f"✗ Error creating PDF: {e}")
        print("  Note: Make sure reportlab is installed: pip install reportlab")
        return False


# Initialize undetected Chrome driver
options = uc.ChromeOptions()
options.add_argument("--start-maximized")

print("Starting Chrome (undetected mode)...")
driver = uc.Chrome(options=options, version_main=None, use_subprocess=True)

# Files to save data
posts_filename = 'linkedin_python_freelance_posts.xlsx'
hashtags_filename = 'linkedin_hashtags_unique.xlsx'
pdf_filename = 'linkedin_posts_report.pdf'

# Check if files exist to append data
if os.path.exists(posts_filename):
    existing_df = pd.read_excel(posts_filename)
    all_posts = existing_df.to_dict('records')
else:
    all_posts = []

# Dictionary to store unique hashtags with their counts
if os.path.exists(hashtags_filename):
    hashtags_df = pd.read_excel(hashtags_filename)
    hashtags_dict = dict(zip(hashtags_df['Hashtag'], hashtags_df['Count']))
else:
    hashtags_dict = {}

try:
    # Open LinkedIn
    print("Opening LinkedIn...")
    driver.get("https://www.linkedin.com")

    print("\n" + "=" * 60)
    print("SETUP INSTRUCTIONS:")
    print("=" * 60)
    print("1. Login to LinkedIn (if not already logged in)")
    print("2. Search for 'python freelance' in the search bar")
    print("3. Click on 'Posts' tab")
    print("4. Come back here for options")
    print("=" * 60)
    input("\nPress Enter when you're ready...")

    while True:
        print("\n" + "=" * 60)
        print("📋 CHOOSE AN OPTION:")
        print("=" * 60)
        print("1. 📊 Count visible posts")
        print("2. 🔄 Auto-scroll to load more posts")
        print("3. 📥 Extract posts from current page")
        print("4. 👋 Exit")
        print("=" * 60)

        choice = input("\nEnter your choice (1/2/3/4): ").strip()

        if choice == "1":
            print("\n📊 COUNTING VISIBLE POSTS...")
            print("=" * 60)
            try:
                visible_posts = driver.find_elements(By.CSS_SELECTOR, "div.feed-shared-update-v2")
                post_count = len(visible_posts)
                print(f"✓ Total visible posts on page: {post_count}")
                print("=" * 60)
            except Exception as e:
                print(f"✗ Error counting posts: {e}")

        elif choice == "2":
            print("\n🔄 AUTO-SCROLLING MODE")
            print("=" * 60)
            print("Starting auto-scroll... Press Ctrl+C to STOP scrolling")
            print("=" * 60)

            scroll_count = 0

            try:
                while True:
                    # Get current post count
                    current_posts = driver.find_elements(By.CSS_SELECTOR, "div.feed-shared-update-v2")
                    posts_count_now = len(current_posts)

                    # Scroll down
                    driver.execute_script("window.scrollTo(0, document.body.scrollHeight);")
                    scroll_count += 1
                    # Random delay between 1.5 to 4 seconds (more human-like)
                    time.sleep(random.uniform(1.5, 4.0))

                    # Check if new posts loaded
                    new_posts = driver.find_elements(By.CSS_SELECTOR, "div.feed-shared-update-v2")
                    new_count = len(new_posts)

                    if new_count > posts_count_now:
                        print(
                            f"📊 Scroll #{scroll_count} - Loaded posts: {posts_count_now} → {new_count} (+{new_count - posts_count_now} new)")
                    else:
                        print(f"📊 Scroll #{scroll_count} - Posts: {new_count} (no new posts loaded)")

            except KeyboardInterrupt:
                final_posts = driver.find_elements(By.CSS_SELECTOR, "div.feed-shared-update-v2")
                print(f"\n✓ Auto-scroll stopped!")
                print(f"✓ Total posts loaded: {len(final_posts)}")
                print("You can now choose option 3 to extract all loaded posts")

        elif choice == "3":
            print("\n📥 EXTRACTING POSTS...")
            print("=" * 60)

            # Scroll to top first
            driver.execute_script("window.scrollTo(0, 0);")
            time.sleep(random.uniform(1.0, 2.5))

            # Create a set of existing post texts for duplicate checking
            existing_post_texts = set()
            for post_data in all_posts:
                if post_data.get('Post_Text'):
                    existing_post_texts.add(post_data['Post_Text'].strip().lower())

            # Find all posts on current page
            posts = driver.find_elements(By.CSS_SELECTOR, "div.feed-shared-update-v2")
            print(f"Found {len(posts)} posts on this page\n")

            duplicates_skipped = 0
            page_posts = []

            for idx, post in enumerate(posts, 1):
                try:
                    # Scroll to post
                    driver.execute_script("arguments[0].scrollIntoView(true);", post)
                    time.sleep(0.3)

                    # Click "see more" button if available to expand full text
                    try:
                        see_more_buttons = post.find_elements(By.CSS_SELECTOR,
                                                              "button.feed-shared-inline-show-more-text__see-more-less-toggle")
                        if see_more_buttons:
                            driver.execute_script("arguments[0].click();", see_more_buttons[0])
                            time.sleep(0.5)
                            print(f"  → Expanded 'see more' for post {idx}")
                    except:
                        pass

                    # Extract author - Try multiple selectors
                    author = "N/A"
                    try:
                        # Method 1: Direct text from title span
                        author_elem = post.find_element(By.CSS_SELECTOR,
                                                        "span.update-components-actor__title span[dir='ltr']")
                        author = author_elem.text.strip()
                    except:
                        try:
                            # Method 2: From aria-label
                            link_elem = post.find_element(By.CSS_SELECTOR, ".update-components-actor__meta-link")
                            aria_label = link_elem.get_attribute("aria-label")
                            if "View:" in aria_label:
                                # Extract name from "View: Vitalii Kolos Premium • 3rd+ Chief Marketing Officer..."
                                parts = aria_label.split("View:")[1].strip()
                                # Remove Premium badge and connection degree
                                author = parts.split("Premium")[0].split("•")[0].strip()
                        except:
                            try:
                                author = post.find_element(By.CSS_SELECTOR, "span.feed-shared-actor__name").text.strip()
                            except:
                                author = "N/A"

                    # Extract post text
                    post_text = "N/A"
                    try:
                        post_text = post.find_element(By.CSS_SELECTOR,
                                                      "div.feed-shared-update-v2__description").text.strip()
                    except:
                        try:
                            post_text = post.find_element(By.CSS_SELECTOR, "div.update-components-text").text.strip()
                        except:
                            try:
                                post_text = post.find_element(By.CSS_SELECTOR, "[dir='ltr']").text.strip()
                            except:
                                post_text = "N/A"

                    # Check for duplicate post content
                    if post_text != "N/A" and post_text.strip().lower() in existing_post_texts:
                        duplicates_skipped += 1
                        print(f"⊘ Skipped post {idx} - Duplicate content")
                        continue

                    # Extract post time with better parsing
                    post_time = "N/A"
                    try:
                        # Try to get the text that shows "1d •" or "2h •" etc
                        time_elem = post.find_element(By.CSS_SELECTOR,
                                                      "span.update-components-actor__sub-description span[aria-hidden='true']")
                        time_text = time_elem.text.strip()
                        # Extract just the time part (before the bullet)
                        if "•" in time_text:
                            post_time = time_text.split("•")[0].strip()
                        else:
                            post_time = time_text
                    except:
                        try:
                            time_elem = post.find_element(By.CSS_SELECTOR,
                                                          "span.update-components-actor__sub-description")
                            post_time = time_elem.text.strip().split("•")[0].strip()
                        except:
                            try:
                                post_time = post.find_element(By.CSS_SELECTOR,
                                                              "span.feed-shared-actor__sub-description").text.strip()
                            except:
                                post_time = "N/A"

                    # Extract engagement metrics
                    try:
                        likes_element = post.find_element(By.CSS_SELECTOR,
                                                          "span.social-details-social-counts__reactions-count")
                        likes = likes_element.text.strip()
                    except:
                        likes = "0"

                    try:
                        comments_element = post.find_element(By.CSS_SELECTOR, "button[aria-label*='comment']")
                        comments_text = comments_element.text.strip()
                        comments = ''.join(filter(str.isdigit, comments_text)) or "0"
                    except:
                        comments = "0"

                    try:
                        reposts_element = post.find_element(By.CSS_SELECTOR, "button[aria-label*='repost']")
                        reposts_text = reposts_element.text.strip()
                        reposts = ''.join(filter(str.isdigit, reposts_text)) or "0"
                    except:
                        reposts = "0"

                    try:
                        post_link = post.find_element(By.CSS_SELECTOR,
                                                      "a[data-control-name='view_article']").get_attribute('href')
                    except:
                        try:
                            post_link = post.find_element(By.CSS_SELECTOR, "a.app-aware-link").get_attribute('href')
                        except:
                            post_link = "N/A"

                    # Extract hashtags from post text
                    hashtags = re.findall(r'#\w+', post_text)
                    hashtags_str = ', '.join(hashtags) if hashtags else ""

                    # Clean post text (remove hashtags and extra spaces)
                    post_text_clean = clean_post_text(post_text, hashtags_str)

                    # Update hashtags dictionary
                    for tag in hashtags:
                        tag_lower = tag.lower()
                        hashtags_dict[tag_lower] = hashtags_dict.get(tag_lower, 0) + 1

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
                        'Extracted_At': get_ist_time()
                    }

                    page_posts.append(post_data)
                    existing_post_texts.add(post_text.strip().lower())
                    print(f"✓ Extracted post {idx} by {author[:40]} - Posted: {post_time}")

                    # Random delay between posts (simulate human reading time: 0.8-2.5 seconds)
                    time.sleep(random.uniform(0.8, 2.5))

                except Exception as e:
                    print(f"✗ Error extracting post {idx}: {e}")
                    continue

            # Add to main list
            all_posts.extend(page_posts)

            # Save posts to Excel
            if all_posts:
                df = pd.DataFrame(all_posts)
                df.to_excel(posts_filename, index=False)
                print(f"\n✓ Saved {len(page_posts)} new posts (Total: {len(all_posts)} posts)")
                if duplicates_skipped > 0:
                    print(f"⊘ Skipped {duplicates_skipped} duplicate posts")
                print(f"✓ Posts saved to: {posts_filename}")

                # Save to PDF
                save_to_pdf(all_posts, pdf_filename)

            # Save unique hashtags
            if hashtags_dict:
                hashtags_list = [{'Hashtag': tag, 'Count': count}
                                 for tag, count in sorted(hashtags_dict.items(), key=lambda x: x[1], reverse=True)]
                hashtags_df = pd.DataFrame(hashtags_list)
                hashtags_df.to_excel(hashtags_filename, index=False)
                print(f"✓ Unique hashtags saved to: {hashtags_filename} ({len(hashtags_dict)} unique hashtags)")

        elif choice == "4":
            print("\n👋 Exiting...")
            break

        else:
            print("\n❌ Invalid choice! Please enter 1, 2, 3, or 4")

except KeyboardInterrupt:
    print("\n\n✓ Stopped by user")
    if all_posts:
        print(f"✓ Total posts extracted so far: {len(all_posts)}")
        print(f"✓ Posts data saved to: {posts_filename}")
    if hashtags_dict:
        print(f"✓ Unique hashtags saved to: {hashtags_filename} ({len(hashtags_dict)} unique hashtags)")

except Exception as e:
    print(f"\n✗ An error occurred: {e}")

finally:
    print("\nClosing browser...")
    try:
        driver.quit()
    except:
        pass
    print("Done!")