"""Fetch pinned CC0 source meshes for independent reference rendering only."""

from pathlib import Path
import json
import hashlib
import requests
import concurrent.futures
import time

ROOT = Path(__file__).resolve().parents[1]
HOME = ROOT / "data/experiments/beta-v1"
QUAT = "https://huggingface.co/datasets/codepawl/quaternius-glb/resolve/4f4ad38960aafc5918fd039e32b081953d956dcd/engine/"
KAY = "https://raw.githubusercontent.com/KayKit-Game-Assets/KayKit-Character-Pack-Adventures-1.0/672074b73ba276876a19e8816ecdc5241817ab47/addons/kaykit_character_pack_adventures/Characters/gltf/"
GROUPS = {
    "humanos": {
        "animatedmen": "Male_Casual Male_LongSleeve Male_Shirt Male_Suit",
        "animatedwomen": "Female_Alternative Female_Casual Female_Dress Female_TankTop",
        "rpgcharacters": "Cleric Monk Ranger Rogue Warrior Wizard",
        "knightcharacter": "KnightCharacter",
        "cyberpunkgamekit": "Character",
        "kaykit": "Barbarian Knight Mage Rogue",
    },
    "animais": {
        "farmanimal": "Cow Horse Llama Pig Pug Sheep Zebra",
        "animateddinosaurs": "Apatosaurus Parasaurolophus Stegosaurus Trex Triceratops Velociraptor",
        "animatedfish": "Dolphin Manta-ray Shark Whale",
        "easyenemy": "Frog Snake Spider",
    },
    "veiculos": {
        "cars": "Cop NormalCar1 SUV SportsCar Taxi",
        "publictransport": "Ambulance Bicycle Bus SchoolBus Train",
        "ships": "CruiseShip Lifeboat Sail-ship Viking-boat",
        "spaceships": "Spaceship Spaceship2 Spaceship3 Spaceship5",
        "animatedtanks": "Tank Tank3",
    },
    "objetos": {
        "furniture": "Bed BookCaseBooks Chair Closet CoffeeTable Lamp Plant Sofa Stool Vase",
        "survival": "Backpack Compass_Open GasCan Pan PropaneTank Radio Tent",
        "rpg": "Barrel Book Shield",
    },
    "criaturas": {
        "cutemonsters": "Alien Bat Bee Cactus Crab Cthulhu Cyclops Demon Ghost Mushroom Skull Tree YellowDragon Yeti",
        "animatedmonster": "Skeleton Slime",
        "animatedmech": "George Leela Mike Stan",
    },
}


YAW = {
    "publictransport__Bicycle": 180,
    "publictransport__SchoolBus": 270,
    "publictransport__Train": 180,
    "furniture__BookCaseBooks": 90,
    "furniture__Chair": 90,
    "furniture__Sofa": 90,
    "furniture__Closet": 90,
    "furniture__Bed": 90,
    "survival__Radio": 180,
    "rpg__Book": 90,
}


def cases():
    for category, packs in GROUPS.items():
        entries = [
            (pack, name) for pack, names in packs.items() for name in names.split()
        ]
        assert len(entries) == 20
        for pack, name in entries:
            key = pack + "__" + name
            kay = pack == "kaykit"
            yield dict(
                id=key,
                category=category,
                yaw=YAW.get(key, 0),
                author="Kay Lousberg" if kay else "Quaternius",
                license="CC0-1.0",
                source=KAY + name + ".glb" if kay else QUAT + key + "/" + key + ".glb",
            )


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def fetch(item):
    path = HOME / "source" / (item["id"] + ".glb")
    if not path.exists():
        for delay in (0, 2, 5):
            time.sleep(delay)
            try:
                resp = requests.get(item["source"], timeout=40)
                resp.raise_for_status()
                data = resp.content
                if not data.startswith(b"glTF") or len(data) != int.from_bytes(
                    data[8:12], "little"
                ):
                    raise ValueError("invalid GLB")
                path.write_bytes(data)
                break
            except (ValueError, requests.RequestException) as exc:
                if delay == 5:
                    raise RuntimeError(item["id"]) from exc
    return dict(item, mesh_sha256=sha(path))


if __name__ == "__main__":
    (HOME / "source").mkdir(parents=True, exist_ok=True)
    with concurrent.futures.ThreadPoolExecutor(5) as pool:
        rows = list(pool.map(fetch, cases()))
    if len(set(r["mesh_sha256"] for r in rows)) != 100:
        raise ValueError("duplicate mesh")
    (HOME / "sources.json").write_text(json.dumps(rows, indent=2), encoding="utf8")
    print("100 distinct CC0 source files")
