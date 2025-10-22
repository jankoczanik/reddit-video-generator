# Reddit Video Generator

A Python application that converts Reddit posts and comments into engaging videos with Minecraft footage.

## Author:

Developed by [Janko](https://github.com/jankoczanik)

## Features:

- Fetches posts from r/AskReddit and selects comments
- Converts the Reddit post/comment into text-to-speech with gTTS
- Generates synchonized subtitles with OpenAI Whisper
- Uses MoviePy and PIL to compose video & audio
- Outputs MP4 videos with Minecraft parkour footage

## Example

[![Watch on YouTube](https://img.youtube.com/vi/MmezOZwWoCQ/0.jpg)](https://youtube.com/shorts/MmezOZwWoCQ)

## How to Use:

1. Clone the repository
2. Navigate to the project folder
3. Install required Python packages

`pip install -r requirements.txt`

4. Run the script

`python main.py`

5. Follow the prompts to generate videos

## Requirements:

- Python 3.10+
- gTTS
- OpenAI Whisper
- MoviePy
- Pillow
- Requests
- Pydub
- [ffmpeg](https://ffmpeg.org/download.html).

## Credits:

- Reddit content accessed via public endpoints
- Text-to-speech powered by [gTTS](https://pypi.org/project/gTTS/)
- Subtitles powered by [OpenAI Whisper](https://github.com/openai/whisper)
- Video composition powered by [MoviePy](https://zulko.github.io/moviepy/)
- Minecraft footage sourced from [Ko-fi](https://ko-fi.com/s/cbb3540a01)