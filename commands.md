##### Activating Virtual Environment

```Shell
source .venv/bin/activate
```

##### Data Builder Command

```Shell
python -m around_globe.dataset_builder
```

##### Test Command

```Shell
pytest -v
```

##### Project Structure Command

```Shell
tree -I "venv|.venv|env|pycache|.pyc|.git|.pytest_cache|.mypy_cache|build|dist|.egg-info"
```

##### Demo Distractor Generation

```Shell
python -m around_globe.demo_distractors
```

##### Demo Question Generator

```Shell
python -m around_globe.demo_questions
```

##### Streamlit Quiz UI Run Command

```Shell
python -m streamlit run app.py
```
