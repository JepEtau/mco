from collections import Counter, UserDict
from pprint import pprint
from typing import Any

from hytils import darkgrey, yellow



class FrameCache(UserDict):
    def __init__(self, debug: bool = False):
        super().__init__()
        self.occurrences: Counter = Counter()
        self.cached: Counter = Counter()
        self.exceptions: set = set()
        self.debug: bool = debug
        self.replacements: dict[int, int] = {}
        self.segments: list[tuple[int, int, int]] = []


    def __getitem__(self, key: Any) -> Any:
        if self.debug:
            print(darkgrey(f"ImageCache: GET {key}"))

        if key not in self.data:
            return None

        item = super().__getitem__(key)
        if item is not None:
            self.cached[key] -= 1
            if self.debug:
                print(darkgrey(f"  try removing {key}: {self.cached[key]}"))

            if self.cached[key] <= 0:
                del self.cached[key]
                del self.data[key]
                if self.debug:
                    print("  Delete item from cache")

        elif self.debug:
            print(darkgrey(f"  ImageCache: not in cache"))

        return item


    def __setitem__(self, key: Any, item: Any) -> None:
        if self.debug:
            print(darkgrey(f"  ImageCache: Add {key}"))
        if key in self.exceptions:
            if self.debug:
                print("  not cacheable, discard")
            return
        if key not in self.cached:
            self.cached[key] = self.occurrences[key] + 1
            if self.debug:
                print(darkgrey(f"  set cached item of {key} to {self.cached[key]}"))
        else:
            self.cached[key] += 1
            if self.debug:
                print(darkgrey(f"  add cached item of {key} -> {self.cached[key]}"))
        return super().__setitem__(key, item)


    def _set_exceptions(self) -> None:
        """Do not cache the frames that will be replaced. save the keys
        """
        self.exceptions = set(self.replacements.keys())
        if self.debug:
            print(yellow("set exceptions"))
            pprint(self.exceptions)


    def set_replaced_frames(self, replacements: dict[int, int]) -> None:
        """Save a counter of times a frame will be retrieved
        """
        self.replacements = replacements
        self.occurrences: Counter = Counter(replacements.values())
        if self.debug:
            print(yellow("set occurrences"))
            pprint(self.occurrences)
        self._set_exceptions()


    def add(self, key: Any, item: Any, set_occurence: bool = True) -> None:
        """Add an item to the cache.
            if set_occurence is False, the nb of occurrences
            is not modified.
            This boolean is used by the ReplaceNode to not count
            an additionnal occurence if an item is put in cache while
            used
        """
        # if key not in self.occurrences:
        #     return
        self.__setitem__(key, item)
        # if not set_occurence:
        #     self.occurrences[key] -= 1


    def add_loop_segment(self, segment: tuple[int, int, int]) -> None:
        """segment: (start, loop, ref)
        """
        start, loop, ref = segment
        # start, end (inc.), frame used as ref
        self.segments.append(
            (start, start + loop - 1, ref)
        )


    def to_replace(self, f_no: int) -> bool:
        for s in self.segments:
            if s[0] <= f_no <= s[1] and f_no != s[2]:
                # print(darkgrey(f"   discard {f_no} (loop: {s[1] - s[0]}, ref: {s[2]})"))
                return True

        if f_no in self.replacements:
            # print(darkgrey(f"   discard {f_no} (replaced)"))
            return True

        return False


    def get_out_f_no(self, f_no: int) -> int:
        for s in self.segments:
            if s[0] <= f_no <= s[1]:
                # print(darkgrey(f"  ignore {f_no} because replace by loop {s[2]}"))
                return s[2]

        if f_no in self.replacements:
            return self.replacements[f_no]

        return f_no
