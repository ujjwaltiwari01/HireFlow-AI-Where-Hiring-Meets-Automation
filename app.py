"""
THE FRONT DOOR of our app.

When you type:  streamlit run app.py
Python opens THIS file first.

Think of it like pressing the "Start" button on a video game.
We don't put all the game code here — we just say "Hey, start the game!"
"""

# "import" = borrow code from another file (like calling a friend for help)
from hireflow.ui.app import main

# This special line means: "Only run main() if someone started THIS file directly"
# (Not if another file imported this one)
if __name__ == "__main__":
    main()  # Go! Start the website!
