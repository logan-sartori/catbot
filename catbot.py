#!/usr/bin/python3.12

from config import ConfigLoader
from notification import NotificationService

from monitor import LostDogsAndCats, MonitoringSystem


def main():
    # Load configuration
    config_path = "config.json"
    users, discord_config = ConfigLoader.load_config(config_path)

    if not users or not discord_config:
        print("[catbot] Failed to load configuration")
        return

    # Initialize services
    notification_service = NotificationService(users, discord_config)
    system = MonitoringSystem(notification_service)

    # Add monitors
    cat_monitor = LostDogsAndCats()
    system.add_monitor(cat_monitor)

    # Start monitoring
    system.run()

if __name__ == "__main__":
    main()
