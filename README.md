
<img width="1693" height="168" alt="Ghex main banner" src="https://github.com/user-attachments/assets/2336ed58-fe06-4388-962e-97bfbf14860c" />

GameHex is a different take on a hex editor, with a greater focus on ease of use and ui for the user. 

It is primarily meant to help with repetitive tasks, editing many files that have the same layout and sharing knowledge with people who dont know how to use a hex editor.

It was created due to me getting into hex editing encrypted gamefiles, and finding a lack of useful editors for this usecase.

It uses a very simple scripting language, allowing people to create "Suites", for specific games/programs/files.  
You create scripts that the program then ties to an extension or even a full filename, if you need it to be very specific.

When the user then opens a file with an extension or filename the program has a script for, it creates a simple overview of all the read values, which can then be edited and written to the file.  
It can also use lists of known values to create dropdowns.

The program is alpha, not very feature-rich, and it is my first "proper" program. It is currently very specificaly made for what I needed it to do, so I'm sure there's a lot that could be added to make it much more useful for other tasks.  

---

## Running from source

Install the GUI dependency with `python -m pip install -r requirements.txt`, then run `python GameHex.py`.

Loaded values can be saved over the current file or saved to a new path with **Save As**. **Undo** steps back through unsaved field edits and array operations, one action per press; saving clears its history. Array rows marked `removable` can be removed and restored; rows marked `addable` can insert another copy after that row. Update any separate array-count field manually.

<img width="1693" height="168" alt="Ghex features banner" src="https://github.com/user-attachments/assets/1c2facc9-e0a1-45ab-9fbc-0a9ae27c310b" />


  - A simple clean ui, for easy editing of values
 
  - A simple scripting language to find the values in a file
 
  - Localization support (english and danish included)
 
  - Settings file, where you can change colors, language and enable/disable extra info in the log
 
  - Expandable Suite system allowing support for an infinite amount of file types


------
  
Please include the log or error file if you report a bug, aswell as a description of what you were trying to do, what you expected to happen and what actually happened.

For an example suite, you can check out my Ghost Recon Breakpoint one on nexus:  
TBD

Documentation for the scripting language:  
https://github.com/sila0164/GameHex-Editor/blob/main/GHEX-Language.md


