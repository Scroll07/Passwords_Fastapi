from enum import StrEnum


class SortByVaults(StrEnum):
    NAME = "name"
    ENTRIES = "entries"
    CREATED_AT = "created_at"
    
class PushStatuses(StrEnum):
    PUSHED = 'pushed'
    UP_TO_DATE = 'up_to_date'
    OUTDATED = 'outdated'
    OVERWRITTEN = 'overwritten'
    CREATED = 'created'
    NOT_FOUND = 'not_found'
    
class PullStatuses(StrEnum):
    PULLED = 'pulled'
    UP_TO_DATE = 'up_to_date'
    LOCAL_AHEAD = 'local_ahead'
    NOT_FOUND = 'not_found'