import os
import re

import requests
from bs4 import BeautifulSoup
import json
import logging

logging.basicConfig(level=logging.INFO)

DEFAULT_TIMEOUT_SECONDS = 30
DEFAULT_XQUIK_BASE_URL = 'https://xquik.com'
XQUIK_API_CONTRACT = '2026-04-29'


def extract_tweet_id(tweet_url):
    if tweet_url.isdigit():
        return tweet_url
    match = re.search(r'/status(?:es)?/(\d+)', tweet_url)
    if match is None:
        return None
    return match.group(1)


def normalize_xquik_reply(reply):
    if not isinstance(reply, dict):
        return None

    reply_content = reply.get('text')
    if not isinstance(reply_content, str) or reply_content == '':
        return None

    author = reply.get('author')
    username = ''
    if isinstance(author, dict) and isinstance(author.get('username'), str):
        username = author['username']

    created_at = (
        reply.get('created')
        or reply.get('created_at')
        or reply.get('createdAt')
        or ''
    )

    return {
        'commentId': str(reply.get('id') or ''),
        'replyContent': reply_content,
        'createdAt': created_at,
        'twitterUsername': username,
    }


def fetch_comments_with_xquik(tweet_url, api_key, base_url=DEFAULT_XQUIK_BASE_URL):
    tweet_id = extract_tweet_id(tweet_url)
    if tweet_id is None:
        logging.error('Could not find a tweet ID in the URL.')
        return []

    url = f"{base_url.rstrip('/')}/api/v1/x/tweets/{tweet_id}/replies"
    headers = {
        'Accept': 'application/json',
        'Authorization': f'Bearer {api_key}',
        'xquik-api-contract': XQUIK_API_CONTRACT,
    }

    try:
        logging.info(f'Fetching comments for tweet ID: {tweet_id}')
        response = requests.get(
            url,
            headers=headers,
            params={'pageSize': 100},
            timeout=DEFAULT_TIMEOUT_SECONDS,
        )
        response.raise_for_status()
        payload = response.json()
        replies = payload.get('tweets', [])
        if not isinstance(replies, list):
            return []

        comments = []
        for reply in replies:
            comment = normalize_xquik_reply(reply)
            if comment is not None:
                comments.append(comment)

        logging.info(f'Extracted {len(comments)} comments.')
        return comments
    except requests.exceptions.RequestException as e:
        logging.error(f'Error fetching Xquik replies: {e}')
        return []


def fetch_comments(tweet_url, xquik_api_key=None):
    """
    Fetches comments from a given tweet URL.
    Args:
        tweet_url (str): URL of the tweet to scrape comments from.
        xquik_api_key (str): Optional Xquik API key for API-backed replies.
    Returns:
        list: List of comments extracted from the tweet.
    """
    api_key = xquik_api_key or os.environ.get('XQUIK_API_KEY')
    if api_key:
        return fetch_comments_with_xquik(tweet_url, api_key)

    try:
        logging.info(f"Fetching comments for tweet: {tweet_url}")
        response = requests.get(tweet_url, timeout=DEFAULT_TIMEOUT_SECONDS)
        response.raise_for_status()
        
        soup = BeautifulSoup(response.text, 'html.parser')
        comments = []

        for comment in soup.find_all('div', {'data-testid': 'tweetText'}):
            comment_data = {
                'commentId': comment.get('data-tweet-id'),
                'replyContent': comment.get_text(),
                'createdAt': comment.find_next('time').get('datetime')
            }
            comments.append(comment_data)
        
        logging.info(f"Extracted {len(comments)} comments.")
        return comments
    except requests.exceptions.RequestException as e:
        logging.error(f"Error fetching tweet: {e}")
        return []

def save_comments_to_file(comments, filename='comments.json'):
    """
    Saves the extracted comments to a JSON file.
    Args:
        comments (list): List of comment dictionaries.
        filename (str): File name to save the comments.
    """
    try:
        with open(filename, 'w') as f:
            json.dump(comments, f, indent=4)
        logging.info(f"Comments saved to {filename}")
    except Exception as e:
        logging.error(f"Error saving comments: {e}")

if __name__ == "__main__":
    tweet_url = "https://twitter.com/some_tweet"  # Example tweet URL
    comments = fetch_comments(tweet_url)
    save_comments_to_file(comments)
