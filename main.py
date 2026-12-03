
# "training": lädt nur training.py, Bedienung im REPL
MODUS = "sortieren"

if MODUS == "training":
    import training
else:
    import sorter

    sorter.doSorting()
