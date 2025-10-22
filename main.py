import requests
import random
import textwrap
import os
import re
import whisper
from gtts import gTTS
from pydub import AudioSegment
from moviepy.editor import (
    VideoFileClip, AudioFileClip, CompositeVideoClip, concatenate_videoclips, ImageClip, vfx
)
from moviepy.video.io.bindings import PIL_to_npimage
from PIL import Image, ImageDraw, ImageFont
from datetime import datetime

MINECRAFT_VIDEO = 'minecraft_parkour.mp4'
OUTPUT_VIDEO = 'final_output.mp4'
TEMP_AUDIO_FOLDER = 'temp_audio'
REDDIT_USER_AGENT = 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36'  # Realistic user agent to bypass API

def extract_post_id(url):
    if '/comments/' in url:
        # Format: https://reddit.com/r/subreddit/comments/post_id/title/
        parts = url.split('/comments/')
        if len(parts) > 1:
            post_id = parts[1].split('/')[0]
            return post_id
    elif '/r/' in url and len(url.split('/')) >= 6:
        # Alternative format: https://reddit.com/r/subreddit/comments/post_id/
        parts = url.split('/')
        for i, part in enumerate(parts):
            if part == 'comments' and i + 1 < len(parts):
                return parts[i + 1]
    return "unknown_post"

def get_random_askreddit_post_url():
    
    headers = {'User-Agent': REDDIT_USER_AGENT}
   
    try:
        response = requests.get('https://www.reddit.com/r/AskReddit/random.json', headers=headers, timeout=10)
        if response.status_code == 200:
            post_data = response.json()
            post_info = post_data[0]['data']['children'][0]['data']
            post_permalink = post_info['permalink']
            return f"https://www.reddit.com{post_permalink}"
    except Exception as e:
        print(f"Random endpoint failed: {e}")

    try:
        print("Falling back to hot posts...")
        response = requests.get('https://www.reddit.com/r/AskReddit/hot.json?limit=25', headers=headers, timeout=10)
        if response.status_code == 200:
            post_data = response.json()
            posts = post_data['data']['children']
            non_stickied = [post for post in posts if not post['data']['stickied']]
            if non_stickied:
                random_post = random.choice(non_stickied)
                post_permalink = random_post['data']['permalink']
                return f"https://www.reddit.com{post_permalink}"
    except Exception as e:
        print(f"Hot posts fallback failed: {e}")
    
    raise Exception("Failed to fetch any AskReddit post. Please try again later or use a specific URL.")

def get_reddit_post(url, num_comments=1):
    json_url = url.rstrip('/') + '.json'
    headers = {'User-Agent': REDDIT_USER_AGENT}
    response = requests.get(json_url, headers=headers)
    if response.status_code != 200:
        raise Exception(f"Failed to fetch Reddit post JSON: {response.status_code}")
    post_data = response.json()
    post_info = post_data[0]['data']['children'][0]['data']
    question_title = post_info['title']
    question_author = post_info['author']

    comments = post_data[1]['data']['children']
    comments = [c for c in comments if c['kind'] == 't1']
    valid_comments = []
    used_indices = set()
    attempts = 0
    max_attempts = len(comments) * 2  # Try at most twice the number of comments
    while len(valid_comments) < num_comments and attempts < max_attempts:
        idx = random.randrange(len(comments))
        if idx in used_indices:
            attempts += 1
            continue
        random_comment = comments[idx]['data']
        comment_text = random_comment['body']
        comment_author = random_comment['author']
        # Optional: Make responses at least 100 characters, 
        #           and not contain certain special characters
        if (len(comment_text) > 100 and "/" not in comment_text and "-" not in comment_text and ")." not in comment_text and "—" not in comment_text):
            valid_comments.append((comment_text, comment_author))
            used_indices.add(idx)
        attempts += 1
    if not valid_comments:
        valid_comments = [("No suitable comment found!", "unknown")]
    return question_title, question_author, valid_comments

def create_question_card(text, username, size, fontsize=60, padding=10, radius=7):
    W, H = size
    img = Image.new("RGBA", size, (255, 255, 255, 0))  # Transparent BG
    draw = ImageDraw.Draw(img)
    
    # Rounded rectangle BG
    draw.rounded_rectangle([(0, 0), (W, H)], radius=radius, fill=(255, 255, 255, 255))
    
    available_width = W - (padding * 2)
    available_height = H - (padding * 2) - 80 
    
    current_fontsize = fontsize * 2.5  # Question text w/ larger font
    font = ImageFont.truetype(r'C:\Windows\Fonts\Arial.ttf', current_fontsize)
    small_font = ImageFont.truetype(r'C:\Windows\Fonts\Arial.ttf', current_fontsize // 10)  # Much smaller font for subreddit and username
    
    try:
        bold_font_path = r'C:\Windows\Fonts\Arialbd.ttf'  # Bold Arial
        bold_font = ImageFont.truetype(bold_font_path, current_fontsize // 10)
    except:
        bold_font = small_font
    
    # Subreddit at top
    subreddit_text = "r/AskReddit"
    subreddit_x = padding + 2  # left padding
    subreddit_y = padding + 2  # top padding
    draw.text((subreddit_x, subreddit_y), subreddit_text, font=bold_font, fill=(50, 50, 50))  # Dark gray, bold
    
    # Username below subreddit
    username_text = username
    username_bbox = draw.textbbox((0, 0), username_text, font=small_font)
    ux = padding + 2       # left padding
    uy = subreddit_y + 20  # top padding
    draw.text((ux, uy), username_text, font=small_font, fill=(120, 120, 120))  # Lighter gray
    
    # Maximize font size
    while current_fontsize > 24:  # 24pt bare minimum
        font = ImageFont.truetype(r'C:\Windows\Fonts\Arial.ttf', current_fontsize)
        
        sample_text = "The quick brown fox jumps over the lazy dog"
        sample_bbox = draw.textbbox((0, 0), sample_text, font=font)
        avg_char_width = (sample_bbox[2] - sample_bbox[0]) / len(sample_text)
        max_chars_per_line = int(available_width / avg_char_width)
        
        wrapped_lines = textwrap.wrap(text, width=max_chars_per_line, break_long_words=True, break_on_hyphens=False)
        wrapped_text = "\n".join(wrapped_lines)
        
        bbox = draw.multiline_textbbox((0, 0), wrapped_text, font=font)
        text_width = bbox[2] - bbox[0]
        text_height = bbox[3] - bbox[1]
        
        if text_width <= available_width and text_height <= available_height:
            break
        
        current_fontsize -= 4  # Reduce font size
    
    text_x = padding + 2  # left padding
    text_y = uy + 22      # top padding
    
    draw.multiline_text((text_x, text_y), wrapped_text, font=font, fill='black', align='left')
    
    return PIL_to_npimage(img)

def generate_tts(text, output_path, language='en'):
    tts = gTTS(text, lang=language)
    tts.save(output_path)

def generate_question_tts(text, output_path):
    tts = gTTS(text, lang='en', tld='co.uk')
    tts.save(output_path)

def get_word_timestamps_whisper(audio_path):
    model = whisper.load_model("base")
    result = model.transcribe(audio_path, word_timestamps=True)
    words = []
    for segment in result['segments']:
        for w in segment['words']:
            words.append({
                'word': w['word'].strip(),
                'start': w['start'],
                'end': w['end']
            })
    return words

def create_video(question, question_username, comment, comment_username, speed_factor=1):
    
    # Generate TTS for question
    os.makedirs(TEMP_AUDIO_FOLDER, exist_ok=True)
    question_audio_path = os.path.join(TEMP_AUDIO_FOLDER, "question.mp3")
    generate_question_tts(question, question_audio_path)
    question_audio = AudioSegment.from_file(question_audio_path)
    
    # Remove emojis
    comment_no_emoji = remove_emojis(comment)
    
    # Generate TTS for comment
    tts_audio_path = os.path.join(TEMP_AUDIO_FOLDER, "full_comment.mp3")
    generate_tts(comment_no_emoji, tts_audio_path)
    tts_audio = AudioSegment.from_file(tts_audio_path)

    # Create a second pause
    pause_duration = 1000
    pause_audio = AudioSegment.silent(duration=pause_duration)

    # Get timestamps using Whisper
    word_timestamps = get_word_timestamps_whisper(tts_audio_path)

    # Use exact words from the original comment for captions
    comment_words = re.findall(r"\S+", comment_no_emoji)
    min_len = min(len(word_timestamps), len(comment_words))
    for i in range(min_len):
        word_timestamps[i]['word'] = comment_words[i]
    for i in range(min_len, len(word_timestamps)):
        word_timestamps[i]['word'] = ''

    if word_timestamps:
        last_word_end = word_timestamps[-1]['end']
        tts_audio = tts_audio[:int((last_word_end + 1) * 1000)]  # Convert to milliseconds, add 1 second buffer

    # get minecraft parkour footage
    base_video = VideoFileClip(MINECRAFT_VIDEO)
    
    # Start at a random point in the video for variety
    max_start_time = base_video.duration - (question_audio.duration_seconds + 1 + tts_audio.duration_seconds)
    random_start = random.uniform(0, max_start_time)
    
    total_duration = question_audio.duration_seconds + 1 + tts_audio.duration_seconds
    
    # Create question card clip
    question_img = create_question_card(question, question_username, (350, 160))
    box_height = question_img.shape[0]
    y_pos = int(base_video.h * 0.5 - box_height // 2)
    question_card_clip = (
        ImageClip(question_img)
        .set_duration(question_audio.duration_seconds + 0.5)
        .set_position(("center", y_pos))
    )

    # trim minecraft footage
    video = base_video.subclip(random_start, random_start + total_duration)

    # Combine
    question_audio_clip = AudioFileClip(question_audio_path)
    pause_audio_clip = AudioFileClip(question_audio_path).set_start(question_audio.duration_seconds)  # This will be silent
    comment_audio_clip = AudioFileClip(tts_audio_path).set_start(question_audio.duration_seconds + 1)
    
    from moviepy.audio.AudioClip import AudioClip
    def make_silence(duration):
        return AudioClip(lambda t: 0, duration=duration)
    
    silence_clip = make_silence(1)
    silence_clip = silence_clip.set_start(question_audio.duration_seconds)
    
    # Concatenate audio clips
    from moviepy.audio.AudioClip import CompositeAudioClip
    combined_audio = CompositeAudioClip([question_audio_clip, silence_clip, comment_audio_clip])
    video = video.set_audio(combined_audio)

    # Create subtitle clips based on Whisper timestamps
    subtitle_clips = []
    subtitle_height = 120 
    subtitle_y = int(base_video.h * 0.4)
    
    for i, word_info in enumerate(word_timestamps):
        word_img = create_word_image_with_full_text(word_timestamps, i, base_video.w, subtitle_height, fontsize=60)
        clip = (
            ImageClip(word_img)
            .set_start(word_info['start'] + question_audio.duration_seconds + 1)  # shift by question duration + pause
            .set_duration(word_info['end'] - word_info['start'])
            .set_position(("center", subtitle_y))
        )
        subtitle_clips.append(clip)

    # Compose all together
    final_video = CompositeVideoClip([video, question_card_clip] + subtitle_clips)
    output_path = OUTPUT_VIDEO
    final_video.write_videofile(output_path, codec='libx264', audio_codec='aac')

    # Speed up the video if requested
    if speed_factor != 1:
        sped_up_path = f"spedup_{OUTPUT_VIDEO}"
        speed_up_video(output_path, sped_up_path, speed_factor)
        print(f"Sped up video saved to: {sped_up_path}")

def create_word_image_with_full_text(word_timestamps, current_word_index, width, height, fontsize=60):
    img = Image.new("RGBA", (width, height), (255, 255, 255, 0))  # transparent BG
    draw = ImageDraw.Draw(img)
    
    caption_fontsize = int(fontsize * 0.7)
    font = ImageFont.truetype(r'C:\Windows\Fonts\Arial.ttf', caption_fontsize)
    
    word_widths = []
    full_text = ""
    for word_info in word_timestamps:
        word = word_info['word']
        word_bbox = draw.textbbox((0, 0), word, font=font)
        word_w = word_bbox[2] - word_bbox[0]
        word_widths.append(word_w)
        full_text += word + " "
    
    current_word_start_x = 0
    for i in range(current_word_index):
        current_word_start_x += word_widths[i]
        if i < len(word_timestamps) - 1:  # Add space width
            space_bbox = draw.textbbox((0, 0), " ", font=font)
            space_w = space_bbox[2] - space_bbox[0]
            current_word_start_x += space_w
    
    current_word_center_x = current_word_start_x + word_widths[current_word_index] // 2

    full_bbox = draw.textbbox((0, 0), full_text, font=font)
    full_text_width = full_bbox[2] - full_bbox[0]
    
    # Center word
    text_x = (width // 2) - current_word_center_x
    text_y = (height - (full_bbox[3] - full_bbox[1])) // 2
    
    current_x = text_x
    for i, word_info in enumerate(word_timestamps):
        word = word_info['word']
        
        # Make current word visible, others invisible
        if i == current_word_index:
            # black stroke
            for dx in range(-5, 6):
                for dy in range(-5, 6):
                    if dx**2 + dy**2 <= 25:
                        draw.text((current_x + dx, text_y + dy), word, font=font, fill='black')
            # white text
            draw.text((current_x, text_y), word, font=font, fill='white')
        else:
            draw.text((current_x, text_y), word, font=font, fill=(255, 255, 255, 0))  # invisible
        
        # Add space between each word
        if i < len(word_timestamps) - 1:
            space_bbox = draw.textbbox((0, 0), " ", font=font)
            space_w = space_bbox[2] - space_bbox[0]
            current_x += word_widths[i] + space_w
        else:
            current_x += word_widths[i]
    
    return PIL_to_npimage(img)

def speed_up_video(input_path, output_path, speed_factor=2):
    clip = VideoFileClip(input_path)
    sped_up = clip.fx(vfx.speedx, speed_factor)
    sped_up.write_videofile(output_path, codec='libx264', audio_codec='aac')

# Remove emojis from text
def remove_emojis(text):
    emoji_pattern = re.compile(
        "["
        "\U0001F600-\U0001F64F"  # emoticons
        "\U0001F300-\U0001F5FF"  # symbols & pictographs
        "\U0001F680-\U0001F6FF"  # transport & map symbols
        "\U0001F1E0-\U0001F1FF"  # flags (iOS)
        "\U00002700-\U000027BF"  # Dingbats
        "\U000024C2-\U0001F251"  # Enclosed characters
        "]+",
        flags=re.UNICODE
    )
    return emoji_pattern.sub(r'', text)

def main():
    global OUTPUT_VIDEO
    use_random = input("Do you want a random r/AskReddit post? (y/n): ").strip().lower()
    num_videos = int(input("How many output videos do you want? ").strip())
    speed_factor = float(input("Enter speed factor (e.g., 1 for normal, 2 for 2x faster): ").strip())
    
    if use_random == 'y':
        # Generate multiple random posts, one for each video
        for i in range(num_videos):
            print(f"\n--- Generating Video {i+1}/{num_videos} ---")
            reddit_url = get_random_askreddit_post_url()
            print(f"Random post selected: {reddit_url}")
            
            post_id = extract_post_id(reddit_url)
            question, question_username, valid_comments = get_reddit_post(reddit_url, num_comments=1)
            
            if valid_comments:
                comment, comment_username = valid_comments[0]
                print(f"[Video {i+1}] Question (u/{question_username}): {question}")
                print(f"[Video {i+1}] Selected comment (u/{comment_username}): {comment}")
                current_time = datetime.now().strftime("%H-%M-%S")
                output_filename = f"{current_time}.mp4"
                OUTPUT_VIDEO = output_filename
                create_video(question, question_username, comment, comment_username, speed_factor=speed_factor)
            else:
                print(f"[Video {i+1}] No suitable comment found, skipping...")
    else:
        reddit_url = input("Enter Reddit post URL: ").strip()
        post_id = extract_post_id(reddit_url)
        question, question_username, valid_comments = get_reddit_post(reddit_url, num_comments=num_videos)

        use_custom_comment = input("Do you want to enter a custom comment? (y/n): ").strip().lower()
        if use_custom_comment == 'y':
            custom_comment = input("Enter your custom comment: ").strip()
            custom_username = input("Enter the username for the comment: ").strip()
            for i in range(num_videos):
                print(f"[Video {i+1}] Question (u/{question_username}): {question}")
                print(f"[Video {i+1}] Custom comment (u/{custom_username}): {custom_comment}")
                current_time = datetime.now().strftime("%H-%M-%S")
                output_filename = f"{current_time}.mp4"
                OUTPUT_VIDEO = output_filename
                create_video(question, question_username, custom_comment, custom_username, speed_factor=speed_factor)
        else:
            for i, (comment, comment_username) in enumerate(valid_comments):
                print(f"[Video {i+1}] Question (u/{question_username}): {question}")
                print(f"[Video {i+1}] Selected comment (u/{comment_username}): {comment}")
                current_time = datetime.now().strftime("%H-%M-%S")
                output_filename = f"{current_time}.mp4"
                OUTPUT_VIDEO = output_filename
                create_video(question, question_username, comment, comment_username, speed_factor=speed_factor)

    # Cleanup
    import shutil
    if os.path.exists(TEMP_AUDIO_FOLDER):
        shutil.rmtree(TEMP_AUDIO_FOLDER)

if __name__ == '__main__':
    main()
