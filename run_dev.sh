#!/bin/bash

if [ ! -d venv ]; then
	sudo apt install python3.12-venv -y
	python3 -m venv venv
	. ./venv/bin/activate
	pip install -r ./requirements.txt
fi

. ./venv/bin/activate
python3 ./app/catbot.py
