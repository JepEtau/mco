from __future__ import annotations
from collections import OrderedDict
from configparser import ConfigParser
from copy import copy, deepcopy
import re
import sys
from logger import log
import os
from pathlib import Path
from pprint import pprint

from utils.p_print import lightgreen, red
from ._types import (
    GeometryAction,
    GeometryActionParameter,
    Selection,
    TargetSceneGeometry,
)
from utils.mco_types import (
    Scene,
    ChapterVideo,
    VideoSrc,
)
from typing import TYPE_CHECKING
if TYPE_CHECKING:
    from scene.src_scene import SrcScene

from parsers import (
    ChapterGeometry,
    DetectInnerRectParams,
    Chapter,
    credit_chapter_keys,
    non_credit_chapter_keys,
    db,
    SceneGeometry,
)



class GeometryDatabase:

    def __init__(self) -> None:
        self._db: dict[str, dict[int, int]] = {}
        self.modified_scenes: set[str] = set()
        self.history: list = []
        self.history_depth: int = 10


    @staticmethod
    def _key(scene: Scene) -> str:
        k_ep_dst: str = scene['dst']['k_ep']
        return f"{k_ep_dst if k_ep_dst else 'ep00'}:{scene['dst']['k_ch']}:{scene['no']:03}"


    @staticmethod
    def _chapter_key(scene: Scene) -> str:
        k_ep: str = scene['dst']['k_ep']
        k_ch: str = scene['dst']['k_ch']
        if k_ch not in ('g_debut', 'g_fin'):
            return ':'.join((k_ep, k_ch.replace('g_', '')))
        return k_ch


    def initialize(self, selection: Selection) -> None:
        scenes: list[Scene] = selection.scenes
        for scene in scenes:
            # Use the primary scene to avoid conflicts between
            # scenes which share the same scene as source
            # src_scene = scene['src'].primary_scene()
            # src_scene_key: str = self._key(src_scene)
            # if src_scene_key not in self._db:
            #     if 'geometry' in src_scene['scene']:
            #     else:
            #         self._db[src_scene_key] = SceneGeometry()
            try:
                self._db[self._key(scene)] = deepcopy(scene['geometry'])
            except:
                print(f"GeometryDatabase: failed copying from source")

        k_ep, k_ch = selection.k_ep, selection.k_ch

        # TODO: verify this for g_asuivre and g_doc
        ch_video: ChapterVideo
        k_ch_key: str = self._chapter_key(scenes[0])
        if k_ch in ('g_debut', 'g_fin'):
            ch_video = db[k_ch]['video']
        else:
            ch_video = db[k_ep]['video']['target'][k_ch]
        print(f"initialize geometry database: {k_ep}:{k_ch} (k_ch_key: {k_ch_key})")
        if 'geometry' not in ch_video:
            ch_video['geometry'] = ChapterGeometry()
        self._db[k_ch_key] = deepcopy(ch_video['geometry'])


    def clear(self) -> None:
        self._db.clear()
        self.modified_scenes.clear()
        self.history.clear()


    def get(self, src_scene: SrcScene, f_no: int, initial: bool=False) -> int:
        scene: Scene = src_scene['scene']
        try:
            if initial:
                return scene['geometry'][f_no]
        except:
            pass

        _key = self._key(src_scene)
        try:
            geometry_dict = self._db[_key]
        except:
            try:
                self._db[_key] = deepcopy(scene['geometry'])
            except:
                self._db[_key] = {}
        geometry_dict = self._db[_key]

        return (
            geometry_dict[f_no]
            if f_no in geometry_dict
            else f_no
        )


    def get_geometry(self, scene: Scene) -> dict[int, TargetSceneGeometry]:
        scene_key: str = self._key(scene)
        return {
            scene_key: TargetSceneGeometry(
                chapter=self._db[self._chapter_key(scene)],
                scene=self._db[scene_key]
            )
        }


    def get_scene_geometry(self, scene: Scene) -> SceneGeometry:
        return self._db[self._key(scene)]


    def _push_to_history(self):
        self.history.append({
            '_db': deepcopy(self._db),
            'modified_scenes': deepcopy(self.modified_scenes),
        })
        if len(self.history) > self.history_depth:
            self.history = self.history[1:]


    def update_scene_geometry(
        self,
        scene: Scene,
        modification: GeometryAction
    ) -> None:
        parameter, value = modification.parameter, modification.value

        if parameter != 'autocrop':
            self._push_to_history()


        if (
            modification.type == 'set'
            and parameter == 'multiple'
        ):
            scene_key: str = self._key(scene)
            scene_geometry: SceneGeometry = self._db[scene_key]
            scene_geometry.crop = value['crop']
            scene_geometry.keep_ratio = value['keep_ratio']
            scene_geometry.fit_to_width = value['fit_to_width']
            scene_geometry.defined = True
            self.modified_scenes.add(scene_key)

        if parameter == 'width':
            if (
                scene['dst']['k_ch'] not in non_credit_chapter_keys()
                and scene['dst']['k_ch'] not in ('g_debut', 'g_fin')
            ):
                return
            k_ch_key: str = self._chapter_key(scene)
            chapter_geometry: ChapterGeometry = self._db[k_ch_key]
            new = chapter_geometry.width + value
            if 1024 < new <= 1440:
                chapter_geometry.width = new

            self.modified_scenes.add(k_ch_key)

        else:
            scene_key: str = self._key(scene)
            scene_geometry: SceneGeometry = self._db[scene_key]

            if parameter.startswith('crop_'):
                i = 0
                if parameter == 'crop_top':
                    i = 0
                    new = scene_geometry.crop[i] + value
                elif parameter == 'crop_bottom':
                    i = 1
                    new = scene_geometry.crop[i] - value
                elif parameter == 'crop_left':
                    i = 2
                    new = scene_geometry.crop[i] + value
                elif parameter == 'crop_right':
                    i = 3
                    new = scene_geometry.crop[i] - value
                if 0 <= new < 400:
                    scene_geometry.crop[i] = new
                scene_geometry.use_default = False

            elif parameter == 'keep_ratio':
                scene_geometry.keep_ratio = bool(value)

            elif parameter == 'fit_to_width':
                scene_geometry.fit_to_width = bool(value)

            elif parameter == 'detection':
                if modification.type == 'set':
                    scene_geometry.detection_params = deepcopy(value)
                    scene_geometry.custom_detection_params = True

                elif modification.type == 'discard':
                    scene_geometry.detection_params = DetectInnerRectParams()
                    scene_geometry.custom_detection_params = False

            elif parameter == 'autocrop':
                scene_geometry.autocrop = deepcopy(value)

            elif parameter == 'use_ac':
                scene_geometry.use_autocrop = value

            elif parameter == 'copy_ac_to_crop':
                scene_geometry.crop = deepcopy(scene_geometry.autocrop)

            scene_geometry.defined = True
            self.modified_scenes.add(scene_key)


    def is_modified(self, scene: Scene) -> bool:
        if self._key(scene) in self.modified_scenes:
            return True

        if self._chapter_key(scene) in self.modified_scenes:
            return True

        return False


    def modified_scene_nos(self) -> list[int]:
        modified: list[int] = []
        for k in self.modified_scenes:
            if result := re.search(re.compile(r":(\d{3})"), k):
               modified.append(int(result.group(1)))
        return modified


    def undo(self) -> None:
        if len(self.history) > 0:
            log.info('get previous database')
            previous = self.history[-1]
            self._db = previous['_db']
            self.modified_scenes = previous['modified_scenes']
            self.history = self.history[:-1]
        else:
            log.info('history is empty')


    def save(self, scene: Scene):
        if not self.is_modified(scene):
            return

        print("modified scenes:", self.modified_scenes)

        k_scene = self._key(scene)
        scene_geometry: SceneGeometry = self._db[k_scene]
        k_ch: str = scene['dst']['k_ch']
        chapter_geometry: ChapterGeometry | None = None
        k_ch_key: str = self._chapter_key(scene)
        if k_ch_key in self.modified_scenes:
            chapter_geometry: ChapterGeometry = self._db[k_ch_key]

        k_ep: str = scene['dst']['k_ep']
        if k_ch in ('g_debut', 'g_fin'):
            k: str = k_ch
        else:
            k: str = scene['src'].primary_scene().k_ed_ep_ch_no[1]


        pprint(scene_geometry)
        pprint(chapter_geometry)
        print(f"k_ch_key: {k_ch_key}")
        print(f"k_scene: {k_scene}")
        print(f"section: {k_ch}")


        # Chapter: use destination episode
        ch_geometry_fp = str(
            Path(db['common']['directories']['config']) / k_ep / f"{k_ep}_geometry.ini"
        )
        if k_ch not in ('g_asuivre', 'g_doc'):
            if Path(ch_geometry_fp).exists():
                config_geometry = ConfigParser(dict_type=OrderedDict)
                config_geometry.read(ch_geometry_fp)
            else:
                config_geometry = ConfigParser({}, OrderedDict)

            if chapter_geometry is not None:
                k_section: str = k_ch
                if not config_geometry.has_section(k_section):
                    config_geometry.add_section(k_section)

                option = 'width'
                if config_geometry.has_option(k_section, option):
                    print(f"remove: {k_section}: {option}")
                    config_geometry.remove_option(k_section, option)
                config_geometry.set(k_section, option, f"{chapter_geometry.width}")

                with open(ch_geometry_fp, 'w') as config_file:
                    config_geometry.write(config_file)

        else:
            # video_src: VideoSrc = db[k_ep]['video']['target'][k_ch]['default_src']
            # pprint(db[k_ep]['video']['target'][k_ch])
            pprint(scene)
            _k_ep = scene['src'].primary_scene()['k_ed_ep_ch_no'][1]
            ch_geometry_fp = str(
                Path(db['common']['directories']['config']) / _k_ep / f"{_k_ep}_geometry.ini"
            )


        scene_geometry_fp = str(
            Path(db['common']['directories']['config']) / k / f"{k}_geometry.ini"
        )

        print(scene_geometry_fp)
        pprint(scene_geometry)
        pprint(chapter_geometry)
        print(f"k_ch_key: {k_ch_key}")
        print(f"k_scene: {k_scene}")
        print(f"section: {k_ch}")


        # Parse the file
        if Path(scene_geometry_fp).exists():
            config_geometry = ConfigParser(dict_type=OrderedDict)
            config_geometry.read(scene_geometry_fp)
        else:
            config_geometry = ConfigParser({}, OrderedDict)

        # Select section
        k_section: str = scene['src'].primary_scene().k_ed_ep_ch_no[2]
        if not config_geometry.has_section(k_section):
            config_geometry.add_section(k_section)

        # Scene
        if k_scene in self.modified_scenes:
            scene_no: int = scene['no']
            src_scene: Scene = scene['src'].primary_scene().in_scene
            print(red("wrong dst scene_no"))
            option: str = "_". join((
                f"{scene_no:03}",
                src_scene['k_ed'],
                src_scene['k_ep'],
                src_scene['k_ch'],
                f"{src_scene['no']:03}"
            ))

            # Scene
            if config_geometry.has_option(k_section, option):
                print(f"remove: {k_section}: {option}")
                config_geometry.remove_option(k_section, option)

            values: list[str] = []
            if not all([x==0 for x in scene_geometry.crop]):
                values.append(f"crop={':'.join(map(str, scene_geometry.crop))}")

            values.append(f"keep_ratio={'true' if scene_geometry.keep_ratio else 'false'}")
            values.append(f"fit_to_width={'true' if scene_geometry.fit_to_width else 'false'}")
            if scene_geometry.use_default:
                values.append(f"default=true")

            if not all([x==0 for x in scene_geometry.autocrop]):
                values.append(f"autocrop={':'.join(map(str, scene_geometry.autocrop))}")
                if scene_geometry.use_autocrop:
                    values.append(f"use_autocrop=true")

            detection_params: str = f"detection_params="
            if not scene_geometry.custom_detection_params:
                detection_params += "default"
            else:
                params: DetectInnerRectParams = scene_geometry.detection_params
                params_str: str = ":".join(map(str, (
                    params.threshold_min,
                    params.morph_kernel,
                    params.erode_kernel,
                    params.erode_iterations,
                )))
                params_str += f":{'true' if params.do_add_borders else 'false'}"
                detection_params += params_str
            values.append(detection_params)

            values_str: str = ", ".join(values)
            print(lightgreen(values_str))
            config_geometry.set(k_section, option, values_str)

        # Write to the database
        with open(scene_geometry_fp, 'w') as config_file:
            config_geometry.write(config_file)

        # Remove modified
        if k_scene in self.modified_scenes:
            scene['geometry'] = deepcopy(self._db[k_scene])
            self.modified_scenes.remove(k_scene)

        if chapter_geometry is not None:
            chapter: ChapterVideo
            if k_ch in ('g_debut', 'g_fin'):
                chapter = db[k_ch]['video']
            else:
                chapter = db[k_ep]['video']['target'][k_ch]
            chapter['geometry'] = deepcopy(self._db[k_ch_key])
            self.modified_scenes.remove(k_ch_key)

        self.history.clear()
        print("done")


    def discard(self, scene: Scene):
        if not self.is_modified(scene):
            return

        # Scene geometry
        k_scene = self._key(scene)
        self._db[k_scene] = deepcopy(scene['geometry'])
        self.modified_scenes.remove(k_scene)

        # Chapter geometry
        k_ch_key: str = self._chapter_key(scene)
        k_ch: str = scene['dst']['k_ch']
        if k_ch_key in self.modified_scenes:
            chapter: ChapterVideo
            if k_ch in ('g_debut', 'g_fin'):
                chapter = db[k_ch]['video']
            else:
                k_ep: str = scene['dst']['k_ep']
                chapter = db[k_ep]['video']['target'][k_ch]
            self._db[k_ch_key] = deepcopy(chapter['geometry'])
            self.modified_scenes.remove(k_ch_key)

        self.history.clear()
