from abc import ABC, abstractmethod
from dataclasses import dataclass
from typing import Any, List, Dict, Set
from notification import NotificationService
from datetime import datetime
from bs4 import BeautifulSoup

import random
import time
import requests
import threading
import cloudscraper
# import redis

@dataclass()
class Kitty:
    name: str
    gender: str
    age: int
    age_unit: str
    breed: str
    photo_url: str
    intake: str
    site: str

    def __hash__(self):
        return hash((self.name, self.age))

    def __eq__(self, other):
        if isinstance(other, Kitty):
            return self.name == other.name and self.age == other.age
        return False

    def __str__(self):
        return f"{self.name} | {self.gender} | {self.age} {self.age_unit} | {self.breed}\n{self.site}"

class SiteMonitor(ABC):

    DEFAULT_INTERVAL = 60

    def __init__(self, base_url: str, site: str, name: str = "none", polling_interval: int = DEFAULT_INTERVAL):
        self.base_url = base_url
        self.polling_interval = polling_interval
        self.previous_state: Set[Kitty] = set()
        self.name = name
        self.site = site

        # self.redis_client = redis.Redis(
        #     host='localhost',
        #     port=6379,
        #     db=0,
        #     decode_responses=True
        # )

        self.data_key = f"cats:{self.name}"

    @abstractmethod
    def fetch_data(self) -> Any:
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

    def poll(self, monitor: SiteMonitor):
        while(True):
            try:
                print(f"[catbot] fetching <{monitor.name}>...")
                kitties = monitor.standardize_data(monitor.fetch_data())


                if len(monitor.previous_state) != 0 and kitties != monitor.previous_state:
                    kitties = kitties - monitor.previous_state
                    for kitty in kitties:
                        print(f"[catbot] sending new kitty alert for <{monitor.name}>")
                        self.notification_service.send_notification(str(kitty), kitty.photo_url)
                        time.sleep(.25)

                monitor.previous_state = kitties

            except Exception as e:
                print(f"[catbot] error monitoring <{monitor.name}>: {e}")

            seconds = monitor.polling_interval + random.randint(-5, 5)
            time.sleep(seconds)

    def run(self):
        print(f"[catbot] loaded monitors:")
        for monitor in self.monitors:
            print(f" - <{monitor.name}> interval: {monitor.polling_interval} seconds")

        print("[catbot] starting...")

        threads = []
        for monitor in self.monitors:
            thread = threading.Thread(target=self.poll, args=(monitor,))
            thread.start()
            threads.append(thread)

        for thread in threads:
            thread.join()


class LuckyDog(SiteMonitor):
    BASE_URL = "https://www.luckydoganimalrescue.org/adopt/animals?title=&field_an_species_value=Cat&field_an_breed_value=&field_an_age_value=All&field_an_sex_value=All&field_an_size_value=All"
    NAME = "lucky dog"
    SITE = "https://www.luckydoganimalrescue.org/"

    def __init__(self, base_url=None, name=None, site=None):
        super().__init__(
            base_url=base_url or self.BASE_URL,
            name=name or self.NAME,
            site=site or self.SITE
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
                name=name,
                gender=gender,
                age=age,
                age_unit="",
                breed=breed,
                photo_url=photo_url,
                intake="",  # you'll need to extract this if available
                site=self.site
            )

            kitties.add(kitty)
        return kitties

    def fetch_data(self) -> str:
        scraper = cloudscraper.create_scraper()
        response = scraper.get(f"{self.base_url}")
        response.raise_for_status()

        if response.status_code == 200:
            return response.text
        return ""

class LostDogsAndCats(SiteMonitor):
    BASE_URL = "https://new.shelterluv.com/api/v3/available-animals/6954?animalType=Cat"
    NAME = "lost dogs and cats"
    SITE = "https://www.lostdogrescue.org/adopt/cats-for-adoption/"

    def __init__(self, base_url=None, name=None, site=None, polling_interval=None):
        super().__init__(
            base_url=base_url or self.BASE_URL,
            name=name or self.NAME,
            site=site or self.SITE,
            polling_interval=polling_interval or self.DEFAULT_INTERVAL
        )

    def fetch_data(self) -> Dict:
        response = requests.get(f"{self.base_url}")
        return response.json()

    def standardize_data(self, data: Dict) -> Set[Kitty]: 
        animals = data["animals"]
        kitties = []
        for cat in animals:
            try:
                kitty = Kitty(
                    name=cat["name"] or "N/A",
                    gender=cat["sex"] or "N/A",
                    breed=cat["breed"] or "N/A",
                    photo_url= self.get_photo_url(cat["photos"]),
                    age= round(cat["age_group"]["estimated_days"] / 365, 2) or 0,
                    age_unit="years" or "N/A",
                    intake=datetime.fromtimestamp(int(cat["intake_date"])).strftime("%m-%d-%Y") or "N/A",
                    site=self.site
                )
                kitties.append(kitty)
            except Exception as e:
                print(f"[catbot] error creating a Kitty from cat data: {cat["name"]} on {self.site}: {e}")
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

