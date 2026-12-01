import json

from .conversation_json_v4 import CATEGORY, convert_inputs
from .reference_v4 import ConversationJSONV4


def read_hit(value, label):
    if value is None or (isinstance(value, str) and not value.strip()):
        return None
    if isinstance(value, str):
        try:
            value = json.loads(value)
        except json.JSONDecodeError as error:
            raise ValueError(f"{label} 需要一个 Meme Hit V5 JSON 对象。") from error
    if not isinstance(value, dict):
        raise ValueError(f"{label} 需要一个 Meme Hit V5 JSON 对象。")
    if not value or value.get("mode") == "off":
        return None
    if value.get("mode") != "append":
        raise ValueError(f"{label} 的 V5 模式只支持 off 或 append。")
    if value.keys() - {"mode", "visual_core", "matched_text"}:
        raise ValueError(f"{label} 的 V5 append 只接受 mode、visual_core 和 matched_text。")
    core = value.get("visual_core", "")
    if not isinstance(core, str) or not core.strip():
        raise ValueError(f"{label} 的 append 模式需要填写 visual_core。")
    matched = value.get("matched_text", "")
    if not isinstance(matched, str):
        raise ValueError(f"{label} 的 matched_text 必须是文本。")
    hit = {"visual_core": core.strip()}
    if matched.strip():
        hit["matched_text"] = matched.strip()
    return hit


class MemeHitV5:
    CATEGORY = CATEGORY
    FUNCTION = "build"
    RETURN_TYPES = ("STRING",)
    RETURN_NAMES = ("Meme Hit",)
    DESCRIPTION = "接 Conversation JSON V5 的 Meme 01 或 Meme 02。off 不占图号；append 填库图视觉描述。只传参考信息，不传图片。"

    @classmethod
    def INPUT_TYPES(cls):
        return {
            "required": {"mode": (["off", "append"], {"default": "off"})},
            "optional": {
                "visual_core": ("STRING", {"default": "", "multiline": True, "dynamicPrompts": False,
                                           "tooltip": "append 时必填：梗图的关键画面。"}),
                "matched_text": ("STRING", {"default": "", "dynamicPrompts": False,
                                            "tooltip": "选填命中的用户原话。不会自动识别；留空不输出。"}),
            },
        }

    def build(self, mode, visual_core="", matched_text=""):
        hit = read_hit({"mode": mode, "visual_core": visual_core, "matched_text": matched_text}, "Meme Hit V5")
        return (json.dumps({"mode": mode, **hit}, ensure_ascii=False, indent=2) if hit else "",)


class ConversationJSONV5(ConversationJSONV4):
    DESCRIPTION = ("只在 meme_refs 引用补入的库图，不改写用户正文。按 attachment_plan 实际传图："
                   "本轮用户图 → 本轮库图（Meme 01、02）→ 历史图。image_order 只列原对话图，不含库图。")

    def convert(self, conversation, input_format="auto", case_index=1, region="", style_name="", style_prompt="",
                meme_01="", meme_02=""):
        hits = {}
        if conversation and (not isinstance(conversation, str) or conversation.strip()):
            for port, value in (("meme_01", meme_01), ("meme_02", meme_02)):
                hit = read_hit(value, port)
                if hit is not None:
                    hits[port] = hit
        result = convert_inputs({"conversation": conversation, "input_format": input_format, "case_index": case_index,
                                 "region": region, "style_name": style_name, "style_prompt": style_prompt},
                                reference_ports=tuple(hits))
        refs = []
        plan = []
        originals = []
        for index, source in enumerate(json.loads(result["image_order"]), 1):
            image_ref = f"canvas_image_{index}"
            if source in hits:
                plan.append({"image_ref": image_ref, "reference_from": source})
                refs.append({"image_ref": image_ref, **hits[source]})
            else:
                plan.append({"image_ref": image_ref, "source_image": source})
                originals.append(source)
        if refs:
            payload = json.loads(result["json"])
            payload["meme_refs"] = refs
            result["json"] = json.dumps(payload, ensure_ascii=False, indent=2)
        return result["json"], json.dumps(originals), result["warnings"], int(result["case_count"]), json.dumps(plan)
