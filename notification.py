
#!/usr/bin/python3.12

from typing import List
from config import DiscordConfig, User 

import time
import requests
import json

class NotificationService:
    def __init__(self, users: List[User], discord_config: DiscordConfig):
        self.users = users
        self.discord_config = discord_config

    # def reload_config(self, config_path: str):
    #     """Reload configuration from file"""
    #     users, discord_config = ConfigLoader.load_config(config_path)
    #     if users and discord_config:
    #         self.users = users
    #         self.discord_config = discord_config

    def send_notification(self, message: str, image_url: str):
        """Send notifications to Discord"""
        # Create mentions string for all users
        mentions = " ".join(f"<@{user.discord_id}>" for user in self.users)
        full_message = f"{mentions}\n{message}"
        self._send_discord_message(full_message, image_url)

    def _send_discord_message(self, message: str, image_url: str):
        # print(f"[catbot] {message}")
        """Send message using Discord webhook"""
        try:
            payload = {
                "content": message,
                "embeds": [
                    {
                        "image": {
                            "url": image_url
                        }
                    }
                ],
                "allowed_mentions": {
                    "users": [user.discord_id for user in self.users]
                }
            }
            response = requests.post(
                self.discord_config.webhook_url,
                json=payload
            )

            if response.status_code == 429:  # Rate limit hit
                print("[catbot] throttled sending notification, trying again...")
                retry_after = response.json().get('retry_after', 5)
                time.sleep(retry_after)
                # Retry the request
                response = requests.post(
                    self.discord_config.webhook_url,
                    json=payload
                )
                response.raise_for_status()
                print("[catbot] retry successful")

            response.raise_for_status()
            print("[catbot] sent new kitty alert")

        except requests.exceptions.RequestException as e:
            print(f"[catbot] failed to send discord message: {e}")
