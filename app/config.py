from dataclasses import dataclass
from typing import List, Dict

import json

from util import cat_log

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
                discord_config = DiscordConfig.from_dict(data['discord'])
                return users, discord_config
        except FileNotFoundError:
            cat_log(f"config file not found: {config_path}")
            return [], None
        except json.JSONDecodeError:
            cat_log(f"invalid JSON in config file: {config_path}")
            return [], None
        except KeyError as e:
            cat_log(f"missing required field in config: {e}")
            return [], None
