from config import ConfigLoader
from notification import NotificationService
from util import cat_log

from monitor import AnimalWelfareLeague, LostDogsAndCats, LuckyDog, MonitoringSystem


def main():
    # Load configuration
    config_path = "config.json"
    users, discord_config = ConfigLoader.load_config(config_path)

    if not users or not discord_config:
        cat_log("failed to load configuration")
        return

    # Initialize services
    notification_service = NotificationService(users, discord_config)
    system = MonitoringSystem(notification_service)

    # Add monitors
    system.add_monitor(LostDogsAndCats())
    system.add_monitor(LuckyDog(polling_interval=180))
    system.add_monitor(AnimalWelfareLeague())

    # Start monitoring
    print(r"""
              __  __          __
  _________ _/ /_/ /_  ____  / /_     /\_/\
 / ___/ __ `/ __/ __ \/ __ \/ __/   =( o.o )=
/ /__/ /_/ / /_/ /_/ / /_/ / /_        >^< 
\___/\__,_/\__/_.___/\____/\__/   v0.1 
""")
    system.run()

if __name__ == "__main__":
    main()
