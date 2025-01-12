#!/usr/bin/python3.10
from abc import ABC, abstractmethod
from typing import List, Dict
import time
import json
import requests
from dataclasses import dataclass

@dataclass
class DiscordConfig:
    webhook_url: str

    @classmethod
    def from_dict(cls, data: Dict):
        return cls(
            webhook_url=data['webhook_url']
        )
@dataclass
class User:
    name: str
    discord_id: str

    @classmethod
    def from_dict(cls, data: Dict):
        return cls(
            name=data['name'],
            discord_id=data['discord_id']
        )

class SiteMonitor(ABC):
    def __init__(self, base_url: str, polling_interval: int = 300):
        self.base_url = base_url
        self.polling_interval = polling_interval
        self.previous_state: Dict = dict()

    @abstractmethod
    def fetch_data(self) -> Dict:
        """Fetch data from the API - implement for each site"""
        pass

    @abstractmethod
    def compare_states(self, old_state: Dict, new_state: Dict) -> List[str]:
        """Compare old and new states, return list of changes"""
        pass

class ConfigLoader:
    @staticmethod
    def load_config(config_path: str) -> tuple[List[User], DiscordConfig | None]:
        try:
            with open(config_path, 'r') as f:
                data = json.load(f)
                users = [User.from_dict(user) for user in data['users']]
                twilio_config = DiscordConfig.from_dict(data['discord'])
                return users, twilio_config
        except FileNotFoundError:
            print(f"Config file not found: {config_path}")
            return [], None
        except json.JSONDecodeError:
            print(f"Invalid JSON in config file: {config_path}")
            return [], None
        except KeyError as e:
            print(f"Missing required field in config: {e}")
            return [], None

class NotificationService:
    def __init__(self, users: List[User], discord_config: DiscordConfig):
        self.users = users
        self.discord_config = discord_config

    def reload_config(self, config_path: str):
        """Reload configuration from file"""
        users, discord_config = ConfigLoader.load_config(config_path)
        if users and discord_config:
            self.users = users
            self.discord_config = discord_config

    def send_notification(self, message: str):
        """Send notifications to Discord"""
        # Create mentions string for all users
        mentions = " ".join(f"<@{user.discord_id}>" for user in self.users)
        full_message = f"{mentions}\n{message}"

        self._send_discord_message(full_message)

    def _send_discord_message(self, message: str):
        print(f"[catbot] {message}")
        """Send message using Discord webhook"""
        try:
            payload = {
                "content": message,
                "allowed_mentions": {
                    "users": [user.discord_id for user in self.users]
                }
            }

            response = requests.post(
                self.discord_config.webhook_url,
                json=payload
            )
            response.raise_for_status()

            if response.status_code == 429:  # Rate limit hit
                retry_after = response.json().get('retry_after', 5)
                time.sleep(retry_after)
                # Retry the request
                response = requests.post(
                    self.discord_config.webhook_url,
                    json=payload
                )
                response.raise_for_status()

        except requests.exceptions.RequestException as e:
            print(f"Failed to send Discord message: {e}")

class MonitoringSystem:
    def __init__(self, notification_service: NotificationService):
        self.monitors: List[SiteMonitor] = []
        self.notification_service = notification_service

    def add_monitor(self, monitor: SiteMonitor):
        self.monitors.append(monitor)

    def run(self):

        print("[catbot] Sending test message...")
        self.notification_service.send_notification("Test from catbot")
        return
        # while True:
        # for monitor in self.monitors:
        #     try:
        #         new_state = monitor.fetch_data()
        #         if monitor.previous_state:
        #             changes = monitor.compare_states(monitor.previous_state, new_state)
        #             if changes:
        #                 for change in changes:
        #                     self.notification_service.send_notification(change)
        #         monitor.previous_state = new_state
        #     except Exception as e:
        #         print(f"Error monitoring {monitor.base_url}: {e}")
        #     time.sleep(min(m.polling_interval for m in self.monitors))

# Example implementation for a specific site
class CatSiteMonitor(SiteMonitor):
    def fetch_data(self) -> Dict:
        response = requests.get(f"{self.base_url}/api/cats")
        return response.json()

    def compare_states(self, old_state: Dict, new_state: Dict) -> List[str]:
        changes = []
        # Implement comparison logic
        return changes

def main():
    # Load configuration
    config_path = "config.json"
    users, discord_config = ConfigLoader.load_config(config_path)

    if not users or not discord_config:
        print("Failed to load configuration")
        return

    # Initialize services
    notification_service = NotificationService(users, discord_config)
    system = MonitoringSystem(notification_service)

    # Add monitors
    cat_monitor = CatSiteMonitor("https://new.shelterluv.com/api/v3/available-animals/6954?animalType=Cat&embedded=1&iframeId=shelterluv_wrap_1734015196&columns=1", polling_interval=300)
    system.add_monitor(cat_monitor)

    # Start monitoring
    system.run()

if __name__ == "__main__":
    main()
