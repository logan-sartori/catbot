from abc import ABC, abstractmethod
from dataclasses import asdict, dataclass
from typing import Any, List, Dict, Set, cast
from notification import NotificationService
from session import SessionManager, make_request
from datetime import datetime, timedelta
from bs4 import BeautifulSoup
from os import environ

import random
import time
import requests
import threading
import json
import redis

from util import cat_log

@dataclass()
class Kitty:
    state: str
    name: str
    gender: str
    age: str
    breed: str
    photo_url: str
    intake: str
    site: str

    def __hash__(self):
        return hash((self.name, self.age, self.site))

    def __eq__(self, other):
        if isinstance(other, Kitty):
            return self.name == other.name and self.site == other.site
        return False

    def __str__(self):
        return f"{self.state} | {self.name} | {self.gender} | {self.age} | {self.breed}\n{self.site}"

    def to_json(self):
        return json.dumps(asdict(self))

    @classmethod
    def from_json(cls, json_str):
        return cls(**json.loads(json_str))

class SiteMonitor(ABC):

    DEFAULT_INTERVAL = 60

    def __init__(self, state: str, base_url: str, site: str, name: str = "none", polling_interval: int = DEFAULT_INTERVAL):
        self.base_url = base_url
        self.polling_interval = polling_interval
        # self.previous_state: Set[Kitty] = set()
        self.name = name
        self.site = site
        self.state = state

        self.redis_client = redis.Redis(
            host=environ.get("REDIS_HOST") or "localhost",
            port=int(environ.get("REDIS_PORT") or 6379),
            db=0,
            decode_responses=True
        )

        self.data_key = f"cats:{self.name}"

    def get_previous_state(self) -> Set[Kitty]:
        kitties = set()
        stored_kitties = cast(Set[Kitty], self.redis_client.smembers(self.data_key))

        for kitty_json in stored_kitties:
            try:
                kitty = Kitty.from_json(kitty_json)
                kitties.add(kitty)
            except Exception as e:
                cat_log(f"error deserializing kitty from redis: {e}")

        return kitties

    def update_previous_state(self, kitties: Set[Kitty]):
        kitty_jsons = {kitty.to_json() for kitty in kitties}

        pipe = self.redis_client.pipeline()
        pipe.delete(self.data_key)

        if kitty_jsons:
            pipe.sadd(self.data_key, *kitty_jsons)
        pipe.execute()

    @abstractmethod
    def fetch_data(self, session: SessionManager) -> Any:
        """Fetch data from the API - implement for each site"""
        pass

    @abstractmethod
    def standardize_data(self, data: Any) -> Set[Kitty]:
        """Standarize the data into state of Kitties"""
        pass

class MonitoringSystem:
    def __init__(self, notification_service: NotificationService):
        self.monitors: List[SiteMonitor] = []
        self.notification_service = notification_service

    def add_monitor(self, monitor: SiteMonitor):
        self.monitors.append(monitor)

    def monitor_site(self, monitor: SiteMonitor, session: SessionManager):
        while(True):
            try:
                cat_log(f"fetching <{monitor.name}>...")
                current_kitties = monitor.standardize_data(monitor.fetch_data(session))
                previous_kitties = monitor.get_previous_state()

                if len(previous_kitties) != 0 and current_kitties != previous_kitties:
                    new_kitties = current_kitties - previous_kitties
                    for kitty in new_kitties:
                        cat_log(f"sending new kitty alert for <{monitor.name}>")
                        self.notification_service.send_notification(str(kitty), kitty.photo_url)
                        time.sleep(.25)

                monitor.update_previous_state(current_kitties)

            except Exception as e:
                cat_log(f"error monitoring <{monitor.name}>: {e}")

            seconds = monitor.polling_interval + random.randint(-5, 5)
            time.sleep(seconds)

    def run(self):
        cat_log(f"loaded monitors:")
        for monitor in self.monitors:
            print(f" - <{monitor.name}> interval: {monitor.polling_interval} seconds")

        cat_log("starting...")

        # Create session manager
        session_manager = SessionManager(refresh_interval=timedelta(hours=6))

        threads = []
        for monitor in self.monitors:
            thread = threading.Thread(target=self.monitor_site, args=(monitor,session_manager))
            thread.start()
            threads.append(thread)

        for thread in threads:
            thread.join()


class LuckyDog(SiteMonitor):
    BASE_URL = "https://www.luckydoganimalrescue.org/adopt/animals?title=&field_an_species_value=Cat&field_an_breed_value=&field_an_age_value=All&field_an_sex_value=All&field_an_size_value=All"
    NAME = "lucky dog"
    SITE = "https://www.luckydoganimalrescue.org/"
    STATE = "VA"

    def __init__(self, polling_interval=None):
        super().__init__(
            state=self.STATE,
            base_url=self.BASE_URL,
            name=self.NAME,
            site=self.SITE,
            polling_interval=polling_interval or self.DEFAULT_INTERVAL
        )

    def standardize_data(self, data: str) -> Set[Kitty]:
        soup = BeautifulSoup(data, 'html.parser')
        kitties = set()
        # Find all relevant sections (assuming there's one per cat)
        cat_sections = soup.find_all('div', class_='content-item')

        for cat_section in cat_sections:
            # Extract name, gender, breed, etc.
            name = cat_section.find('span', class_='field-content').get_text(strip=True)
            gender = cat_section.find('div', class_='views-field-field-an-sex').get_text(strip=True)  # for gender
            breed = cat_section.find('div', class_='views-field-field-an-breed').get_text(strip=True)  # for breed
            age= cat_section.find('div', class_='views-field-field-an-age').get_text(strip=True)  # for age
            photo_url = cat_section.find('img')['src']

            # Create Kitty object
            kitty = Kitty(
                state=self.STATE,
                name=name,
                gender=gender,
                age=age,
                breed=breed,
                photo_url=photo_url,
                intake="",  # you'll need to extract this if available
                site=self.site
            )

            kitties.add(kitty)
        return kitties

    def fetch_data(self, session: SessionManager) -> str:
        data = ""
        for i in range(0, 5):
            url = self.base_url + (f"&page={i}" if i != 0 else "")
            response = make_request(url, session)
            if response:
                response.raise_for_status()

                if response.status_code == 200:
                    data = data + response.text
        return data

class AnimalWelfareLeague(SiteMonitor):
    BASE_URL = "https://www.awla.org/adopt/cats"
    NAME = "awla"
    SITE = "https://www.awla.org/adopt/cats"
    STATE = "VA"

    def __init__(self, polling_interval=None):
        super().__init__(
            state=self.STATE,
            base_url=self.BASE_URL,
            name=self.NAME,
            site=self.SITE,
            polling_interval=polling_interval or self.DEFAULT_INTERVAL
        )

    def fetch_data(self, session: SessionManager) -> str:
        response = make_request(f"{self.base_url}", session)
        if response:
            response.raise_for_status()

            if response.status_code == 200:
                return response.text
        return ""

    def standardize_data(self, data: str) -> Set[Kitty]:
        soup = BeautifulSoup(data, 'html.parser')
        kitties = set()
        # Find all relevant sections (assuming there's one per cat)
        cat_sections = soup.find_all('div', class_='pet-grid-overlay')

        for cat_section in cat_sections:
            # Extract name, gender, breed, etc.
            name = cat_section.find('h2', class_='fl-post-title').get_text(strip=True)
            breed = cat_section.find('div', class_='pet-grid-breed').get_text(strip=True)  # for breed

            metadata_elem = cat_section.find('div', class_='pet-grid-meta-group')
            metadata = metadata_elem.find_all('span')

            age = metadata[0].get_text(strip=True)
            gender = metadata[1].get_text(strip=True)

            anchor_tags = soup.find_all("a", title=f"{name}")

            photo_url = ""

            if len(anchor_tags) > 0:
                photo_url = anchor_tags[0].find_all('img')[0].get('src')

            # Create Kitty object
            kitty = Kitty(
                state=self.STATE,
                name=name,
                gender=gender,
                age=age,
                breed=breed,
                photo_url=photo_url,
                intake="",  # you'll need to extract this if available
                site=self.site
            )

            kitties.add(kitty)
        return kitties


class LostDogsAndCats(SiteMonitor):
    BASE_URL = "https://new.shelterluv.com/api/v3/available-animals/6954?animalType=Cat"
    NAME = "lost dogs and cats"
    SITE = "https://www.lostdogrescue.org/adopt/cats-for-adoption/"
    STATE = "VA"

    def __init__(self, state=None, base_url=None, name=None, site=None, polling_interval=None):
        super().__init__(
            base_url=base_url or self.BASE_URL,
            name=name or self.NAME,
            state=self.STATE,
            site=site or self.SITE,
            polling_interval=polling_interval or self.DEFAULT_INTERVAL
        )

    def fetch_data(self, session: SessionManager) -> Dict:
        response = requests.get(f"{self.base_url}")
        return response.json()

    def standardize_data(self, data: Dict) -> Set[Kitty]:
        animals = data["animals"]
        kitties = []
        for cat in animals:
            # Convert the numberrs into a group
            age = round(cat["age_group"]["estimated_days"] / 365, 2) or 0
            if age < 1:
                age = 'Baby'
            elif age > 1 and age < 3:
                age = 'Young'
            else:
                age = 'Adult'

            try:
                kitty = Kitty(
                    state=self.STATE,
                    name=cat["name"] or "N/A",
                    gender=cat["sex"] or "N/A",
                    breed=cat["breed"] or "N/A",
                    photo_url= self.get_photo_url(cat["photos"]),
                    age=age,
                    intake=datetime.fromtimestamp(int(cat["intake_date"])).strftime("%m-%d-%Y") or "N/A",
                    site=self.site
                )
                kitties.append(kitty)
            except Exception as e:
                cat_log(f"error creating a Kitty from cat data: {cat['name']} on {self.site}: {e}")
        return set(kitties)

    def get_photo_url(self, photo_data):
        url = "N/A"
        try:
            url = photo_data[0]["url"]
        except:
            pass

        # They have weird numerical indexing sometimes instead of a list
        for i in range(0, 25):
            try:
                    url = photo_data[str(i)]["url"]
            except:
                pass
        return url

