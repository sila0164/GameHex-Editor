import copy
import os
import struct
import tempfile
from core.common import dev, typelengths

class File:
    def __init__(self, path: str):
        self.path = path
        # reads file as bytes
        with open(path, 'rb') as f:
            self.hex = f.read()
        self.maxoffset = len(self.hex) # the amount of bytes in file
        self.fullname = os.path.basename(path) # the actual filename (needed to find searchpattern)
        # splits the extension. In case a user wants to run the searchpattern on a file that is "unknown"
        self.name, tempextension = os.path.splitext(self.fullname)
        self.extension = tempextension.lstrip('.') 
        self.stat = {} # a dictionary of all added stats for each file
        self.stat_id = 0
        self.arrays = {}
        self.array_for_stat = {}
        self.array_id = 0
        self.hasbeenwritten = False

    def __repr__(self): #all data contained in the class
        return f'Name: {self.name} \nLength: {self.maxoffset}\n\nStats:\n{self.stat}\n\nFull bytes:\n{self.hex}'

    def readtype(self, typename: str, offset: int, endian):
        typelength = typelengths[typename]
        endoffset = offset + typelength
        valuehex = self.hex[offset:endoffset]
        if 'float32' in typename and endian == 'little':
            valueread = struct.unpack('<f', valuehex)[0]
        elif 'float64' in typename and endian == 'little':
            valueread = struct.unpack('<d', valuehex)[0]
        elif 'float32' in typename and endian == 'big':
            valueread = struct.unpack('>f', valuehex)[0]
        elif 'float64' in typename and endian == 'big':
            valueread = struct.unpack('>d', valuehex)[0]
        elif 'uint' in typename:
            valueread = int.from_bytes(valuehex, byteorder=endian, signed=False) # saves the value as an integer
        elif 'int' in typename:
            valueread = int.from_bytes(valuehex, byteorder=endian, signed=True)
        return valueread

    def saveoffset(self, type: str, title: str, offset: int, endian: str, hide: bool, removable: bool, addable: bool, newvalue: int | float | None, dict: dict | None): # reads and saves a "stat" from a specific offset
        id = str(self.stat_id)
        self.stat_id += 1
        self.stat[id] = {}
        self.stat[id]['title'] = title
        self.stat[id]["type"] = type # saves the type for writing
        self.stat[id]["offset"] = offset # saves the offset, again for writing
        self.stat[id]["value"] = str(self.readtype(type, offset, endian)) # reads value @ offset
        self.stat[id]['dict'] = dict
        self.stat[id]['endian'] = endian
        self.stat[id]['hidden'] = hide
        self.stat[id]["newvalue"] = newvalue
        self.stat[id]["removable"] = removable
        self.stat[id]['addable'] = addable
        if dict != None:
            if not str(self.stat[id]['value']) in self.stat[id]['dict']['list_reverse']: # If the value is not on the list, add it as 'Unknown'
                self.stat[id]['dict']['list'][f'Unknown: ' + type] = str(self.stat[id]['value'])
                self.stat[id]['dict']['list_reverse'][str(self.stat[id]['value'])] = f'Unknown: ' + type
        dev(f'File.saveoffset: New stat: ID: {id} - Name: {title} - Value: {self.stat[id]['value']} - {type} @ {offset}')

    def register_array(self, title: str, offset: int, end_offset: int, stat_ids: list[str], removable: bool, addable: bool) -> str | None:
        if end_offset <= offset:
            return None
        if offset < 0 or end_offset > len(self.hex):
            raise ValueError(f'Array {title} has an invalid byte range: {offset}-{end_offset}')

        array_id = f'array_{self.array_id}'
        self.array_id += 1
        self.arrays[array_id] = {
            'title': title,
            'offset': offset,
            'size': end_offset - offset,
            'data': self.hex[offset:end_offset],
            'stat_ids': list(stat_ids),
            'relative_offsets': {
                stat_id: self.stat[stat_id]['offset'] - offset
                for stat_id in stat_ids
            },
            'removable': removable,
            'addable': addable,
            'active': True,
            'copy_number': 0,
        }
        for stat_id in stat_ids:
            self.array_for_stat[stat_id] = array_id
        return array_id

    def is_stat_active(self, stat_id: str) -> bool:
        array_id = self.array_for_stat.get(stat_id)
        return array_id is None or self.arrays[array_id]['active']

    def set_values(self, new_values: dict) -> None:
        normalized_values = {}
        for stat_id, new_value in new_values.items():
            if stat_id not in self.stat:
                raise KeyError(f'Unknown stat ID: {stat_id}')
            if not self.is_stat_active(stat_id):
                continue
            normalized_values[stat_id] = str(self._normalize_value(self.stat[stat_id], new_value))
        for stat_id, value in normalized_values.items():
            self.stat[stat_id]['value'] = value
            self.stat[stat_id]['newvalue'] = None

    def apply_values(self, new_values: dict) -> None:
        normalized_values = {}
        for stat_id, new_value in new_values.items():
            if stat_id not in self.stat:
                raise KeyError(f'Unknown stat ID: {stat_id}')
            if self.is_stat_active(stat_id):
                normalized_values[stat_id] = str(self._normalize_value(self.stat[stat_id], new_value))

        updated_hex = bytearray(self.hex)
        for stat_id, stat in self.stat.items():
            if not self.is_stat_active(stat_id):
                continue
            offset = stat['offset']
            value = normalized_values.get(stat_id, stat['value'])
            data = self._pack_value(stat, value)
            end_offset = offset + len(data)
            if offset < 0 or end_offset > len(updated_hex):
                raise ValueError(f'Stat {stat_id} has an invalid byte range: {offset}-{end_offset}')
            updated_hex[offset:end_offset] = data
        for stat_id, value in normalized_values.items():
            self.stat[stat_id]['value'] = value
            self.stat[stat_id]['newvalue'] = None
        self.hex = bytes(updated_hex)
        self.maxoffset = len(self.hex)

    def remove_array(self, array_id: str) -> None:
        array = self.arrays[array_id]
        if not array['active']:
            raise ValueError(f'Array {array["title"]} is already removed')
        if not array['removable']:
            raise ValueError(f'Array {array["title"]} is not removable')

        offset = array['offset']
        size = array['size']
        end_offset = offset + size
        if offset < 0 or end_offset > len(self.hex):
            raise ValueError(f'Array {array["title"]} has an invalid byte range: {offset}-{end_offset}')
        array['data'] = self.hex[offset:end_offset]
        array['active'] = False
        self.hex = self.hex[:offset] + self.hex[end_offset:]

        removed_stats = set(array['stat_ids'])
        for stat_id, stat in self.stat.items():
            if stat_id not in removed_stats and self.is_stat_active(stat_id) and stat['offset'] >= end_offset:
                stat['offset'] -= size
        for other_id, other_array in self.arrays.items():
            if other_id != array_id and other_array['offset'] >= end_offset:
                other_array['offset'] -= size
        self.maxoffset = len(self.hex)
        self._sort_stats()

    def restore_array(self, array_id: str) -> None:
        array = self.arrays[array_id]
        if array['active']:
            raise ValueError(f'Array {array["title"]} is already present')
        if not array['removable']:
            raise ValueError(f'Array {array["title"]} cannot be restored')

        offset = array['offset']
        size = array['size']
        if offset < 0 or offset > len(self.hex) or len(array['data']) != size:
            raise ValueError(f'Array {array["title"]} cannot be restored at offset {offset}')
        self._shift_for_insert(offset, size, exclude_array_id=array_id)
        self.hex = self.hex[:offset] + array['data'] + self.hex[offset:]
        array['active'] = True
        for stat_id, relative_offset in array['relative_offsets'].items():
            self.stat[stat_id]['offset'] = offset + relative_offset
        self.maxoffset = len(self.hex)
        self._sort_stats()

    def add_array_copy(self, array_id: str) -> str:
        array = self.arrays[array_id]
        if not array['addable']:
            raise ValueError(f'Array {array["title"]} is not addable')

        if array['active']:
            offset = array['offset'] + array['size']
            data = self.hex[array['offset']:offset]
        else:
            offset = array['offset']
            data = array['data']
        if not data:
            raise ValueError(f'Array {array["title"]} has no bytes to copy')

        source_stats = [
            (copy.deepcopy(self.stat[stat_id]), array['relative_offsets'][stat_id])
            for stat_id in array['stat_ids']
        ]
        self._shift_for_insert(offset, len(data), exclude_array_id=array_id)
        self.hex = self.hex[:offset] + data + self.hex[offset:]

        array['copy_number'] += 1
        copy_title = f'{array["title"]} (copy {array["copy_number"]})'
        copy_id = f'array_{self.array_id}'
        self.array_id += 1
        copied_stat_ids = []
        copied_relative_offsets = {}
        for source_stat, relative_offset in source_stats:
            copied_stat_id = str(self.stat_id)
            self.stat_id += 1
            source_stat['title'] = f'{source_stat["title"]} (copy {array["copy_number"]})'
            source_stat['offset'] = offset + relative_offset
            self.stat[copied_stat_id] = source_stat
            copied_stat_ids.append(copied_stat_id)
            copied_relative_offsets[copied_stat_id] = relative_offset
            self.array_for_stat[copied_stat_id] = copy_id

        self.arrays[copy_id] = {
            'title': copy_title,
            'offset': offset,
            'size': len(data),
            'data': data,
            'stat_ids': copied_stat_ids,
            'relative_offsets': copied_relative_offsets,
            'removable': array['removable'],
            'addable': array['addable'],
            'active': True,
            'copy_number': 0,
        }
        self.maxoffset = len(self.hex)
        self._sort_stats()
        return copy_id

    def snapshot(self, new_values: dict | None = None):
        snapshot = copy.deepcopy(self)
        if new_values is not None:
            snapshot.set_values(new_values)
        return snapshot

    def restore_snapshot(self, snapshot) -> None:
        self.__dict__.clear()
        self.__dict__.update(copy.deepcopy(snapshot.__dict__))

    def _shift_for_insert(self, offset: int, size: int, exclude_array_id: str) -> None:
        for stat_id, stat in self.stat.items():
            if self.is_stat_active(stat_id) and stat['offset'] >= offset:
                stat['offset'] += size
        for array_id, array in self.arrays.items():
            if array_id != exclude_array_id and array['offset'] >= offset:
                array['offset'] += size

    def _sort_stats(self) -> None:
        self.stat = dict(sorted(self.stat.items(), key=lambda item: item[1]['offset']))

    @staticmethod
    def _normalize_value(stat: dict, value):
        if stat['dict'] is not None:
            value = str(value)
            try:
                return stat['dict']['list'][value]
            except KeyError:
                if value in stat['dict']['list'].values():
                    return value
                raise ValueError(f'Unknown dropdown value: {value}') from None
        return value

    @staticmethod
    def _pack_value(stat: dict, value) -> bytes:
        typename = stat['type']
        endian = stat['endian']
        if typename == 'float32':
            return struct.pack('<f' if endian == 'little' else '>f', float(value))
        if typename == 'float64':
            return struct.pack('<d' if endian == 'little' else '>d', float(value))
        return int(value).to_bytes(typelengths[typename], byteorder=endian, signed=typename.startswith('int'))
            
    def dictsearch(self, dict, type, offset, endian: str, backwards:bool, cap=None) -> int:
        dev(f'File: Searching from dict for {type} from list. Starting @ {offset}')
        if cap == None:
            cap = self.maxoffset
        else:
            cap = offset + cap
        searchoffset = offset
        search_direction = 1
        if backwards == True:
            search_direction = -1
        while cap > searchoffset:
            search = self.readtype(type, searchoffset, endian)
            if str(search) in dict['list_reverse']:
                dev(f"File: Found {search} @ {searchoffset}")
                return searchoffset
            searchoffset += search_direction
        dev(f"File: Failed to find value. Reached cap: {cap} \n\n{dict}: \n\n")
        return 0

    def intsearch(self, searchstrings: list, type: str, fromoffset: int, endian: str, backwards:bool, cap=None) -> int:
        dev(f"File: Searching for {searchstrings} as {type} from {fromoffset}")
        searchoffset = fromoffset
        search_direction = 1
        if backwards == True:
            search_direction = -1
        if cap == None:
            cap = self.maxoffset
        else:
            cap = fromoffset + cap
        while cap > searchoffset: 
            search = self.readtype(type, searchoffset, endian)
            if str(search) in searchstrings:
                dev(f"File: Found @ {searchoffset}")
                return searchoffset
            searchoffset += search_direction
        dev(f"File: Failed to find {searchstrings}: Reached {cap}")
        return 0

    def write(self, new_values: dict, path: str | None = None):
        dev('File: Writing to file')
        dev(f'New values: {new_values}')
        self.apply_values(new_values)
        target_path = os.path.abspath(path if path is not None else self.path)
        temporary_path = None
        try:
            with tempfile.NamedTemporaryFile(mode='wb', dir=os.path.dirname(target_path), delete=False) as output:
                temporary_path = output.name
                output.write(self.hex)
                output.flush()
                os.fsync(output.fileno())
            os.replace(temporary_path, target_path)
            temporary_path = None
        finally:
            if temporary_path is not None and os.path.exists(temporary_path):
                os.unlink(temporary_path)

        if path is not None:
            self.path = target_path
            self.fullname = os.path.basename(target_path)
            self.name, extension = os.path.splitext(self.fullname)
            self.extension = extension.lstrip('.')
        self.maxoffset = len(self.hex)
        self.hasbeenwritten = True