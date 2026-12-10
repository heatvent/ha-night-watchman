"""Constants for Night Watchman."""

DOMAIN = "night_watchman"

CONF_START = "start"
CONF_END = "end"
CONF_INTERVAL = "interval"
CONF_QUIET_MINUTES = "quiet_minutes"
CONF_NOTIFY_SERVICE = "notify_service"
CONF_ACTIVITY_ENTITIES = "activity_entities"
CONF_ACTIVITY_LIGHTS = "activity_lights"
CONF_ACTIVITY_MOTION = "activity_motion"
CONF_ACTIVITY_DOORS = "activity_doors"
CONF_MONITOR_ALL = "monitor_all"
CONF_EXCLUDE_LIGHTS = "exclude_lights"
CONF_EXCLUDE_MOTION = "exclude_motion"
CONF_EXCLUDE_DOORS = "exclude_doors"
CONF_INCLUDE_ACTIVITY_LIGHTS = "include_activity_lights"
CONF_KEEP_ON_LIGHTS = "keep_on_lights"
CONF_LEAVE_ON_WHEN_AWAY = "leave_on_when_away"
CONF_TURN_OFF_AT_NIGHT = "turn_off_at_night"
CONF_ADDITIONAL_DEVICES = "additional_devices"
CONF_TURN_OFF_ADDITIONAL_DEVICES = "turn_off_additional_devices"
CONF_LOCK_ENTITY = "lock_entity"
CONF_CONTACT_ENTITY = "contact_entity"
CONF_DOORS_TO_LOCK = "doors_to_lock"
CONF_AWAY_ENABLED = "away_enabled"
CONF_AWAY_PEOPLE = "away_people"
CONF_PRESENCE_SIMULATION = "presence_simulation_switch"
CONF_AWAY_ALARM = "away_alarm"
CONF_AWAY_ALARM_MODE = "away_alarm_mode"
CONF_NIGHT_ALARM = "night_alarm"
CONF_NIGHT_ARM = "night_arm"
CONF_NIGHT_ARM_MODE = "night_arm_mode"

# Older option keys kept for reading saved options.
LEGACY_AWAY_KEEP_ON_LIGHTS = "away_keep_on_lights"
LEGACY_INCLUDE_HOME_MODE_ONLY_LIGHTS = "include_home_mode_only_lights"
LEGACY_TURN_OFF_ENTITIES = "turn_off_entities"
LEGACY_INCLUDE_MONITORED_DEVICES = "include_monitored_devices"

AWAY_ALARM_MODES = ("away", "home", "night", "vacation")
DEFAULT_AWAY_ALARM_MODE = "away"
NIGHT_ARM_MODES = ("home", "night")
DEFAULT_NIGHT_ARM_MODE = "home"

SUBENTRY_LOCK = "lock_rule"
SUBENTRY_REPORT = "report_open"

LOCK_SLOTS = 4
PLATFORMS = ["sensor", "switch", "button"]
