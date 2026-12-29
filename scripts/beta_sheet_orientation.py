"""Exercise the web sheet warning on real local vehicle crops using Node."""

import json
import subprocess
from PIL import Image
from beta_manifest import HOME, ROOT


def check():
    data = bytearray()
    records = []
    for job in sorted((HOME / "jobs").iterdir()):
        if (
            not job.name.startswith(("cars__", "publictransport__"))
            or not (job / "review.json").exists()
        ):
            continue
        for role in ("front", "back", "left", "right"):
            with Image.open(job / "references" / (role + "-cell.png")) as im:
                width, height = 180, round(180 * im.height / im.width)
                records.append([job.name, role, width, height])
                data.extend(
                    im.convert("RGBA")
                    .resize((width, height), Image.Resampling.BILINEAR)
                    .tobytes()
                )
    result = subprocess.run(
        [
            "node",
            "--input-type=module",
            "-e",
            """
import {aspect,sideFirst} from './web/reference-sheet.js';
import {readFileSync} from 'node:fs';
const raw=readFileSync(0), out={};
let i=0;
for(const [k,role,width,height] of JSON.parse(process.argv[1])){
 const row=out[k]??={};
 row[role]=aspect({width,height,data:raw.subarray(i,i+width*height*4)});
 i+=width*height*4;
}
for(const row of Object.values(out))row.warn=sideFirst(Object.values(row),Object.keys(row));
console.log(JSON.stringify(out));
""",
            json.dumps(records),
        ],
        cwd=ROOT,
        input=data,
        capture_output=True,
        check=True,
    )
    values = json.loads(result.stdout)
    (ROOT / "docs/experimentos/sheet-orientation.json").write_text(
        json.dumps(values, indent=2) + "\n"
    )
    for k, v in values.items():
        print(k, v["warn"], [round(r, 2) if r else None for r in list(v.values())[:4]])


if __name__ == "__main__":
    check()
