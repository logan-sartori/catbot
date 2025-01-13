
#!/usr/bin/python3.12

from dataclasses import dataclass
from typing import List, Dict

import json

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
            print(f"[catbot] Config file not found: {config_path}")
            return [], None
        except json.JSONDecodeError:
            print(f"[catbot] Invalid JSON in config file: {config_path}")
            return [], None
        except KeyError as e:
            print(f"[catbot] Missing required field in config: {e}")
            return [], None
