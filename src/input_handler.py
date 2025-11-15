import json
from typing import Any, Dict
from apify import Actor


class InputHandler:

    @staticmethod
    async def get_input() -> Dict[str, Any]:
        try:
            actor_input = await Actor.get_input()
            if actor_input:
                print("Input loaded from Actor API")
                return actor_input
        except Exception as e:
            print(f"Failed to load from Actor API: {str(e)}")

        try:
            with open("./apify_storage/key_value_stores/default/INPUT.json") as f:
                data = json.load(f)
                print("Input loaded from Apify storage")
                return data
        except Exception as e:
            print(f"Failed to load from Apify storage: {str(e)}")

        try:
            with open("./input.json") as f:
                data = json.load(f)
                print("Input loaded from local input.json")
                return data
        except Exception as e:
            print(f"Failed to load from local input.json: {str(e)}")

        print("No input file found, using empty input")
        return {}
