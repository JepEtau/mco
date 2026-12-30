import os
from pprint import pprint
import sys
from typing import Any

from PySide6.QtCore import (
    QSettings,
    QObject,
)
from PySide6.QtWidgets import QApplication


class UserPreferences(QObject):

    def __init__(self, tool:str, widget_list: list = []):
        super().__init__()

        if widget_list is None or tool == '':
            raise Exception("Error: tool and widget list must be specified")

        self.editors = widget_list

        settings = QSettings(
            QSettings.Format.IniFormat,
            QSettings.Scope.UserScope,
            "avrestore", tool)
        self.tool = tool

        # Default
        self._preferences = {
            'window': dict(),
            'selection': dict(),
        }

        # for editor in self.editors:
        #     self.preferences.update({editor: dict()})

        # Default geometry (use availableGeometry to avoid overlapping taskbar)
        screens = QApplication.screens()
        screens_count = len(screens)
        avail = screens[0].availableGeometry()
        screen_width = avail.width()
        screen_height = avail.height()

        # (Mandatory) Main window
        if settings.contains('window/screen'):
            self._preferences['window']['screen'] = settings.value('window/screen')
        else:
            self._preferences['window']['screen'] = 0

        self._preferences['window']['has_saved_geometry'] = settings.contains('window/geometry')
        self._preferences['window']['geometry'] = [avail.x(), avail.y(), screen_width, screen_height]
        try:
            if settings.contains('window/geometry'):
                self._preferences['window']['geometry'] = list(
                    map(lambda x: int(x), settings.value('window/geometry').split(':'))
                )
        except:
            pass

        if settings.contains('window/maximized'):
            val = settings.value('window/maximized')
            self._preferences['window']['maximized'] = (
                val if isinstance(val, bool) else str(val).lower() == 'true'
            )
        else:
            self._preferences['window']['maximized'] = not self._preferences['window']['has_saved_geometry']

        # Selection
        try:
            self._preferences['selection']['edition'] = ''
            if settings.contains('selection/edition'):
                self._preferences['selection']['edition'] = settings.value('selection/edition')
        except:
            self._preferences['selection']['edition'] = ''

        self._preferences['selection']['episode'] = ''
        if settings.contains('selection/episode'):
            ep_no_str = settings.value('selection/episode')
            self._preferences['selection']['episode'] = ep_no_str if ep_no_str == '' else int(ep_no_str)

        self._preferences['selection']['k_ch'] = ''
        if settings.contains('selection/part'):
            self._preferences['selection']['k_ch'] = settings.value('selection/part')

        self._preferences['selection']['scene_no'] = 0
        if settings.contains('selection/scene_no'):
            if settings.value('selection/scene_no') != '':
                self._preferences['selection']['scene_no'] = int(settings.value('selection/scene_no'))


        # use the preferences save in the file
        for editor in self.editors:
            try:
                self._preferences[editor]['geometry'] = list(map(lambda x: int(x),
                    settings.value('%s/geometry' % (editor)).split(':')))
                if self._preferences[editor]['geometry'][0] > screen_width and screens_count < 2:
                    self._preferences[editor]['geometry'][0] -= screen_width

                if self._preferences[editor]['geometry'][0] < 0:
                    self._preferences[editor]['geometry'][0] = 0
                if self._preferences[editor]['geometry'][1] < 0:
                    self._preferences[editor]['geometry'][1] = 0

                self._preferences[editor]['widget'] =  settings.value('%s/widget' % (editor))
            except:
                print("preferences for widget [%s]cannot be loaded" % (editor))
                pass

        for group in settings.childGroups():
            if group in ('selection', 'window', 'files_panel'):
                continue
            settings.beginGroup(group)
            self._preferences[group] = {}
            for k in settings.childKeys():
                v: str = settings.value(k)
                if v == 'true':
                    value = True
                elif v == 'false':
                    value = False
                else:
                    value = v
                self._preferences[group][k] = value
            settings.endGroup()

        # Files panel (tree columns & sort state)
        if settings.contains('files_panel/col0_width') or settings.contains('files_panel/sort_col'):
            fp: dict[str, Any] = {}
            for key in ('col0_width', 'col1_width', 'sort_col', 'sort_order'):
                if settings.contains(f'files_panel/{key}'):
                    try:
                        fp[key] = int(settings.value(f'files_panel/{key}'))
                    except (TypeError, ValueError):
                        pass
            if settings.contains('files_panel/splitter_sizes'):
                try:
                    fp['splitter_sizes'] = [
                        int(x) for x in str(settings.value('files_panel/splitter_sizes')).split(':')
                    ]
                except (TypeError, ValueError):
                    pass
            self._preferences['files_panel'] = fp
        print("loaded preferences:")
        pprint(self._preferences)



    def save(self, preferences: dict[str, dict[str, Any] | str]):
        print(f"{__name__}.save preferences")
        pprint(preferences)

        settings = QSettings(
            QSettings.Format.IniFormat,
            QSettings.Scope.UserScope,
            "avrestore", self.tool)

        # (Mandatory) Viewer
        settings.setValue(
            'window/geometry',
            ':'.join(map(lambda x: "%d" % (x), preferences['window']['geometry']))
        )
        settings.setValue('window/screen', 0)
        if 'maximized' in preferences['window']:
            settings.setValue('window/maximized', bool(preferences['window']['maximized']))


        # (Special) Selection
        settings.setValue('selection/episode', preferences['selection']['episode'])
        settings.setValue('selection/part', preferences['selection']['k_ch'])
        try:
            settings.setValue('selection/scene_no', preferences['selection']['scene_no'])
        except:
            pass

        if 'files_panel' in preferences:
            fp = preferences['files_panel']
            for key in ('col0_width', 'col1_width', 'sort_col', 'sort_order'):
                if key in fp:
                    settings.setValue(f'files_panel/{key}', int(fp[key]))
            if 'splitter_sizes' in fp:
                settings.setValue(
                    'files_panel/splitter_sizes',
                    ':'.join(str(int(x)) for x in fp['splitter_sizes']),
                )

        w = 'geometry'
        if w in preferences:
            settings.beginGroup(w)
            for name, value in preferences['geometry'].items():
                settings.setValue(name, value)
            settings.endGroup()


        # # Other widgets (editors)
        # for editor in self.editors:
        #     if editor == 'selection':
        #         # Selection is a special case because and already saved before
        #         continue
        #     try:
        #         settings.setValue('%s/geometry' % (editor),
        #             ':'.join(map(lambda x: "%d" % (x), preferences[editor]['geometry'])))
        #         settings.setValue('%s/widget' % (editor), preferences[editor]['widget'])
        #     except:
        #         print("preferences for widget [%s] cannot be saved" % (editor))
        #         pass


    def save_selection_ep_ch(self, episode: int | str, k_ch: str) -> None:
        settings = QSettings(
            QSettings.Format.IniFormat,
            QSettings.Scope.UserScope,
            "avrestore", self.tool)
        settings.setValue('selection/episode', episode)
        settings.setValue('selection/part', k_ch)
        settings.sync()
        self._preferences['selection']['episode'] = episode
        self._preferences['selection']['k_ch'] = k_ch

    def get_preferences(self):
        return self._preferences

    @property
    def settings(self) -> dict:
        return self._preferences
