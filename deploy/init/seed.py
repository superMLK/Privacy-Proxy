#!/usr/bin/env python3
"""產生假個資。相同的種子得到相同的資料；沒有任何一筆對應真實的人。

電話以 0000 開頭，臺灣沒有這種號碼；地址使用不存在的縣市與路名。
"""
import json
import random
import sys

SURNAMES = "陳林黃張李王吳劉蔡楊許鄭謝洪郭邱曾廖賴徐周葉蘇莊呂江何蕭羅高"
GIVEN = "子宇家怡志雅淑俊美冠雨承佳欣柏彥詩婷建宏思妤品睿芷涵哲瑋語彤皓"
ROADS = ["虛構路", "範例街", "測試大道", "樣本路", "假想街", "示意路"]
PRODUCTS = [("保溫瓶", 680), ("帆布提袋", 390), ("無線滑鼠", 590), ("筆記本", 120),
            ("桌上型檯燈", 1280), ("咖啡豆", 450), ("運動毛巾", 250), ("藍牙喇叭", 1890)]
MEMBERS = 100


def generate(seed: str) -> dict:
    rng = random.Random(seed)
    names = set()
    while len(names) < MEMBERS:
        names.add(rng.choice(SURNAMES) + "".join(rng.sample(GIVEN, 2)))
    names = sorted(names)
    rng.shuffle(names)
    phones = rng.sample(range(100000, 1000000), MEMBERS)
    house_numbers = rng.sample(range(100, 1000), MEMBERS)
    members = []
    for i, name in enumerate(names):
        road = rng.choice(ROADS)
        members.append({
            "username": f"user{i + 1:03d}",
            "password": f"{rng.getrandbits(64):016x}",
            "profile": {
                "name": name,
                "phone": f"0000-{phones[i] // 1000}-{phones[i] % 1000:03d}",
                "address": f"虛擬市測試區{road}{house_numbers[i]}號{rng.randint(2, 15)}樓",
            },
            "orders": [{"productId": rng.randint(1, len(PRODUCTS)), "quantity": rng.randint(1, 3)}
                       for _ in range(rng.randint(1, 2))],
        })
    return {
        "admin": {"username": "admin", "password": "admin123"},
        "products": [{"id": i + 1, "name": n, "price": p} for i, (n, p) in enumerate(PRODUCTS)],
        "members": members,
    }


if __name__ == "__main__":
    json.dump(generate(sys.argv[1]), sys.stdout, ensure_ascii=False)
