#!/usr/bin/python3.12

from abc import ABC, abstractmethod
from dataclasses import dataclass
from typing import List, Dict, Set
from notification import NotificationService
from datetime import datetime

import random
import time
import requests
import threading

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
    def __init__(self, base_url: str, site: str, name: str = "none", polling_interval: int = 30):
        self.base_url = base_url
        self.polling_interval = polling_interval
        self.previous_state: Set[Kitty] = set()
        self.name = name
        self.site = site

    def fetch_data(self) -> Dict:
        """Fetch data from the API - implement for each site"""
        response = requests.get(f"{self.base_url}")
        return response.json()

    @abstractmethod
    def standardize_data(self, data: Dict) -> Set[Kitty]:
        """Standarize the data into state of Kitties"""
        pass

class MonitoringSystem:
    def __init__(self, notification_service: NotificationService):
        self.monitors: List[SiteMonitor] = []
        self.notification_service = notification_service

    def add_monitor(self, monitor: SiteMonitor):
        self.monitors.append(monitor)

    def poll(self, monitor: SiteMonitor):
        print(f"[catbot] fetching {monitor.name}...")
        try:
            kitties = monitor.standardize_data(monitor.fetch_data())

            if kitties != monitor.previous_state:
                kitties = kitties - monitor.previous_state
                for kitty in kitties:
                    self.notification_service.send_notification(str(kitty), kitty.photo_url)
                    time.sleep(.25)
                    # Threading it makes it throttle, don't need instant send so it's fine
                    # threading.Thread(target=self.notification_service.send_notification, args=(str(kitty), kitty.photo_url)).start()

            monitor.previous_state = kitties

        except Exception as e:
            print(f"[catbot] error monitoring <{monitor.name}>: {e}")

    def run(self):
        seconds = 0
        print("[catbot] starting...")
        while True:
            threads = []
            for monitor in self.monitors:
                thread = threading.Thread(target=self.poll, args=(monitor,))
                thread.start()
                threads.append(thread)

            for thread in threads:
                thread.join()

            seconds = min(m.polling_interval for m in self.monitors) + random.randint(-5, 5)
            time.sleep(seconds)
class LuckyDog(SiteMonitor):
    def __init__(self):
        BASE_URL = ""
        NAME = "lucky dog"
        SITE = "https://www.luckydoganimalrescue.org/"
        super().__init__(base_url=BASE_URL, name=NAME, site=SITE)

    def standardize_data(self, data: Dict) -> Set[Kitty]:
        return set()

class LostDogsAndCats(SiteMonitor):
    def __init__(self):
        BASE_URL = "https://new.shelterluv.com/api/v3/available-animals/6954?animalType=Cat"
        NAME = "lost dogs and cats"
        SITE = "https://www.lostdogrescue.org/adopt/cats-for-adoption/"
        super().__init__(base_url=BASE_URL, name=NAME, site=SITE)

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
