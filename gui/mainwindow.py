import dearpygui.dearpygui as dpg
from tkinter import messagebox
from core.common import dev, type_max_value, type_min_value

_undo_history = []


def _set_undo_enabled(enabled: bool):
    if dpg.does_item_exist('undo_button'):
        dpg.configure_item('undo_button', enabled=enabled)


def _collect_ui_values(file) -> dict:
    values = {}
    for stat_id in file.stat:
        if file.is_stat_active(stat_id) and dpg.does_item_exist(stat_id):
            values[stat_id] = dpg.get_value(stat_id)
    return values


def _record_undo(file, previous_values: dict):
    _undo_history.append(file.snapshot(previous_values))
    _set_undo_enabled(True)


def _record_field_undo(file, stat_id: str, previous_value):
    previous_values = _collect_ui_values(file)
    previous_values[stat_id] = previous_value
    _record_undo(file, previous_values)


def int_value_validation(sender, app_data, user_data):
    value_type = user_data[0]
    last_value = user_data[1]
    
    try:
        value = int(app_data)
        if type_min_value[value_type] <= value <= type_max_value[value_type]:
            if value != int(last_value):
                if len(user_data) > 3:
                    _record_field_undo(user_data[2], user_data[3], last_value)
                user_data[1] = value
        else:
            dpg.set_value(sender, str(last_value))

    except ValueError:
        dpg.set_value(sender, str(last_value))


def field_value_changed(_sender, app_data, user_data):
    file, stat_id, previous_value = user_data
    if app_data != previous_value:
        _record_field_undo(file, stat_id, previous_value)
        user_data[2] = app_data


def init(open_function, save_function, save_as_function, undo_function):
    #Creating the window
    debug = True
    print("mainwindow: Creating window")
    title = "GameHex Editor 0.2"
    dpg.create_context()
    dpg.create_viewport(title = title)
    dpg.set_viewport_height(600)
    dpg.set_viewport_width(570)
    if debug == True:
        dpg.set_viewport_width(800)

    with dpg.window(label=title, tag='editor', no_scrollbar=True, no_scroll_with_mouse=True):
        with dpg.menu_bar():
            with dpg.menu(label="File"): #File menu
                dpg.add_menu_item(tag='open_button', label="Open", callback=open_function) # Open button for opening files
                dpg.add_menu_item(tag='save_button', label="Save", callback=save_function, enabled=False)
                dpg.add_menu_item(tag='saveas_button', label="Save As", callback=save_as_function, enabled=False)
                dpg.add_menu_item(tag='undo_button', label="Undo", callback=undo_function, enabled=False)
                #dpg.add_menu_item(tag='settings_button', label=cs.settings.language[36], callback=settings_function) # cs.settings button for opening cs.settings
                #dpg.add_menu_item(tag='close_button', label="Close Program", callback=close_main_window()) # Exit button for exiting the program

    dpg.set_primary_window('editor', True)
    dpg.setup_dearpygui()
    dpg.show_viewport()
    dpg.start_dearpygui()

def create_table(parent: str, name: str, debug: bool = True):
    #Creates a table to contain all the data
    with dpg.table(header_row=False, 
                    borders_innerH=True, 
                    borders_outerH=True, 
                    borders_innerV=True, 
                    borders_outerV=True,
                    tag=name,
                    parent=parent):
        dpg.add_table_column(width_stretch=True)
        #One column to contain the extra debug info
        if debug == True:
            dpg.add_table_column(width_fixed=True, init_width_or_weight=230)
        dpg.add_table_column(width_fixed=True, init_width_or_weight=150)
        dpg.add_table_column(width_fixed=True, init_width_or_weight=140)


def _add_array_header(file, array_id: str, array: dict, debug: bool):
    with dpg.table_row(parent='default'):
        with dpg.group(horizontal=True):
            dpg.add_text(array['title'])
        if debug:
            dpg.add_text('')
        dpg.add_text('')
        with dpg.group(horizontal=True):
            if array['removable']:
                action = 'remove' if array['active'] else 'restore'
                label = 'Remove' if array['active'] else 'Add back'
                dpg.add_button(
                    tag=f'{array_id}_toggle',
                    label=label,
                    callback=array_action,
                    user_data=(file, array_id, action),
                )
            if array['addable']:
                dpg.add_button(
                    tag=f'{array_id}_copy',
                    label='Add copy',
                    callback=array_action,
                    user_data=(file, array_id, 'copy'),
                )


def load_file_to_ui(file, hidehidden: bool = True, debug: bool = True, preserve_undo: bool = False):
    if not preserve_undo:
        _undo_history.clear()
    _set_undo_enabled(bool(_undo_history))
    print(f'MainUI: Opening file')
    with dpg.group(parent='editor',
                   tag='main'):
        pass        

    create_table(parent='main', name='default', debug=debug)

    array_for_stat = {
        stat_id: array_id
        for array_id, array in file.arrays.items()
        for stat_id in array['stat_ids']
    }
    rendered_arrays = set()
    for id, stat in file.stat.items():
        array_id = array_for_stat.get(id)
        if array_id is not None:
            array = file.arrays[array_id]
            if array_id not in rendered_arrays:
                _add_array_header(file, array_id, array, debug)
                rendered_arrays.add(array_id)
            if not array['active']:
                continue

        # Hides the value if hidehidden is false
        if stat['hidden'] and hidehidden:
            print(f'Skipping {stat["title"]}, value is hidden')
            continue

        # Gets the ui title for the value
        title = stat['title']

        # newvalue is a value given in the script to overwrite the actual value in the file
        newvalue = stat['newvalue']
        if newvalue == None:
            value = stat['value']
        else:
            value = newvalue
        
        # If the data is from a list, get the list and make it as a dropdown
        if stat['dict'] != None:
            items_list = stat['dict']['list']
            items_list_reverse = stat['dict']['list_reverse']
        else:
            items_list = None
        
        #gets the data type for the value
        type = stat["type"]

        #Creates a new row in the parent
        with dpg.table_row(parent='default'):

            # Adds the header text.    
            dpg.add_text(title)

            # If debug is enabled show extra details about a given value
            if debug == True:
                offset = stat["offset"]
                endian = stat['endian']
                dpg.add_text('@' + str(offset) + ' as ' + type + ' in ' + endian + ' endian')

            # Adds the correct input depending on value type
            if items_list == None and 'float' in type:
                float_value = float(value)
                dpg.add_input_float(default_value=float(value),
                                    step=0, 
                                    tag=id,
                                    callback=field_value_changed,
                                    user_data=[file, id, float_value],
                                    width=150)
            elif items_list == None and 'int' in type:
                dpg.add_input_text(default_value=str(value),  
                                    tag=id,
                                    decimal=True,
                                    callback=int_value_validation,
                                    user_data=[type, value, file, id],
                                    width=150)
            elif items_list != None:
                selected_item = items_list_reverse[str(value)]
                dpg.add_combo(items=list(items_list.keys()),
                                tag=id,
                                width=150,
                                callback=field_value_changed,
                                user_data=[file, id, selected_item],
                                default_value=selected_item)
            else:
                print(f'Unsupported type {type} for {title}')
            dpg.add_text('')

    # Enables the save button after loading a file
    dpg.configure_item(item='save_button', enabled=True)
    dpg.configure_item(item='saveas_button', enabled=True)
                     

def array_action(_sender, _app_data, user_data):
    file, array_id, action = user_data
    values = _collect_ui_values(file)
    _record_undo(file, values)
    try:
        file.apply_values(values)
        if action == 'remove':
            file.remove_array(array_id)
        elif action == 'restore':
            file.restore_array(array_id)
        elif action == 'copy':
            file.add_array_copy(array_id)
        else:
            raise ValueError(f'Unknown array action: {action}')
    except (KeyError, OSError, OverflowError, ValueError) as error:
        _undo_history.pop()
        _set_undo_enabled(bool(_undo_history))
        messagebox.showerror("Array operation failed", str(error))
        return
    reset_editor()
    load_file_to_ui(file, preserve_undo=True)


def undo(file):
    if not _undo_history:
        return
    snapshot = _undo_history.pop()
    file.restore_snapshot(snapshot)
    reset_editor()
    load_file_to_ui(file, preserve_undo=True)


def write_file_from_ui(file, path: str | None = None):
    file.write(_collect_ui_values(file), path=path)
    _undo_history.clear()
    _set_undo_enabled(False)
        
def reset_editor():
    dev('File is open, resetting editor')
    dpg.delete_item('main')
            

