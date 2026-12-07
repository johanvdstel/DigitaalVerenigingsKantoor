"""Presentation of the already calculated period capacity."""
from dataclasses import dataclass


@dataclass(frozen=True)
class PeriodCapacity:
    services: int
    maximum: int
    sportlink: int | None
    temporary: int
    free: int | None
    overbooked: bool

    graphical: tuple[int, int, int] | None = None

    @property
    def graphical_percentages(self):
        if self.graphical is None or not self.maximum:
            return None
        return self._percentages(self.graphical)

    @property
    def percentages(self):
        if not self.maximum or self.sportlink is None or self.overbooked:
            return None
        return self._percentages((self.sportlink, self.temporary, self.free))

    def _percentages(self, counts):
        floors, remainders = zip(*(divmod(count * 100, self.maximum) for count in counts))
        extra = sorted(range(3), key=lambda index: -remainders[index])[:100 - sum(floors)]
        return tuple(floor + (index in extra) for index, floor in enumerate(floors))


def period_capacity(rows, known):
    rows = tuple(rows)
    graphical = None
    if known:
        sl = dvk = free = 0
        for row in rows:
            source = min(row.source_occupancy, row.maximum_staff)
            temporary = min(row.temporary_occupancy, row.maximum_staff - source)
            sl += source
            dvk += temporary
            free += row.maximum_staff - source - temporary
        graphical = sl, dvk, free
    return PeriodCapacity(
        len(rows), sum(row.maximum_staff for row in rows),
        sum(row.source_occupancy for row in rows) if known else None,
        sum(row.temporary_occupancy for row in rows),
        sum(row.remaining_capacity for row in rows) if known else None,
        known and any(row.source_occupancy + row.temporary_occupancy > row.maximum_staff for row in rows),
        graphical,
    )



def roster_sort_key(row):
    return row.starts_at.date(), row.service_type.casefold(), row.starts_at, row.service_id


def sorted_roster(rows):
    return sorted(rows, key=roster_sort_key)
