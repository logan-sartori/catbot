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
    shelter: str
    name: str
    gender: str
    age: int
    age_unit: str
    breed: str
    photo_url: str
    intake: str

    def __hash__(self):
        return hash((self.name, self.age))
    def __eq__(self, other):
        if isinstance(other, Kitty):
            return self.name == other.name and self.age == other.age
        return False
    def __str__(self):
        return f"{self.shelter} | {self.name} | {self.gender} | {self.age} {self.age_unit} | {self.breed}\n"

class SiteMonitor(ABC):
    def __init__(self, base_url: str, name: str = "None", polling_interval: int = 5):
        self.base_url = base_url
        self.polling_interval = polling_interval
        self.previous_state: Set[Kitty] = set()
        self.name = name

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
        print("[catbot] fetching...")
        try:
            kitties = monitor.standardize_data(monitor.fetch_data())

            if kitties != monitor.previous_state:
                kitties = kitties - monitor.previous_state
                for i, kitty in enumerate(kitties):
                    if(i == 10):
                        break
                    self.notification_service.send_notification(str(kitty), kitty.photo_url)
                print(f"[catbot] sent {kitties.__len__()} kitties")
            else:
                print(f"[catbot] found no kitties")

            monitor.previous_state = kitties

        except Exception as e:
            print(f"Error monitoring {monitor.name}: {e}")

    def run(self):
        seconds = 0
        while True:
            threads = []
            for monitor in self.monitors:
                thread = threading.Thread(target=self.poll, args=(monitor,))
                thread.start()
                threads.append(thread)

            for thread in threads:
                thread.join()

            seconds = min(m.polling_interval for m in self.monitors) + random.randint(0, 1)
            time.sleep(seconds)

# Example implementation for a specific site
class LostDogsAndCats(SiteMonitor):
    def __init__(self):
        LOST_DOGS_AND_CATS_BASE = "https://new.shelterluv.com/api/v3/available-animals/6954?animalType=Cat"
        NAME = "LostDogsAndCats"
        super().__init__(base_url=LOST_DOGS_AND_CATS_BASE, name=NAME)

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
                    shelter=self.name,
                    name=cat["name"] or "N/A",
                    gender=cat["sex"] or "N/A",
                    breed=cat["breed"] or "N/A",
                    photo_url= self.get_photo_url(cat["photos"]),
                    age= round(cat["age_group"]["estimated_days"] / 365, 2) or 0,
                    age_unit="years" or "N/A",
                    intake=datetime.fromtimestamp(int(cat["intake_date"])).strftime("%m-%d-%Y") or "N/A"
                )
                kitties.append(kitty)
            except Exception as e:
                print(f"[catbot] Error creating a Kitty from cat data: {cat["name"]}: {e}")
        return set(kitties) 
