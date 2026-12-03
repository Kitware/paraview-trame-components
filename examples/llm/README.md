# ParaView Lite with LLM

This example expect that you have ParaView 6 installed on your system.

Since ParaView Python does not come with SSL, the regular venv setup can not be
used. Instead, you will have to rely on conda to install ParaView and
ParaView-trame-components.

## Conda setup

```
conda create --name pv-llm python=3.12
conda activate pv-llm
conda install -y paraview-trame-components
pip install trame-llm
```

## Configuration

Create a `.env` file in the working directory (or export the variables) before
running:

```
LLM_PROVIDER=anthropic      # openai | anthropic | gemini | llama
LLM_API_KEY=your-key-here
# LLM_MODEL=claude-opus-4-5 # optional — each provider has a sensible default
# LLM_BASEURL=http://...     # optional — override the API endpoint (useful for llama)
```

Provider defaults when `LLM_MODEL` is not set:

| Provider  | Default model    |
| --------- | ---------------- |
| openai    | gpt-4o           |
| anthropic | claude-opus-4-5  |
| gemini    | gemini-2.0-flash |
| llama     | llama3           |

Then you can run the example

```
python ./examples/llm/pv-lite.py
```

## venv setup [not working because of SSL]

First you need to create a virtual environment with both ParaView trame
components and trame-llm.

```sh
uv venv -p 3.12 .pv-venv
source .pv-venv/bin/activate
uv pip install paraview-trame-components trame-llm
```

To run the example you will need to use `pvpython` like illustrated below.

```
export PVPYTHON=/Applications/ParaView-6.0.1.app/Contents/bin/pvpython
export VENV=$PWD/.pv-venv

$PVPYTHON --venv $VENV ./examples/llm/pv-lite.py
```
