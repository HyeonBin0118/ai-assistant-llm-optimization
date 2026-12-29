"""Install local V35 weights after training. Do not commit the generated file."""
import json
from pathlib import Path
from safetensors.torch import load_file
root=Path(__file__).resolve().parents[2]
base=root/'evaluation/intent/v35'
models=[{k:v.tolist() for k,v in load_file(base/(name+'.safetensors')).items()} for name in ['base','intent']]
js='const vocab='+ (base/'vocab.json').read_text(encoding='utf8')+';const models='+json.dumps(models,separators=(',',':'))+';'
(root/'app/static/models35.js').write_text(js,encoding='utf8')
