"""Opt-in official text-to-video adapters. Network only to fixed API hosts.

Result URLs are returned transiently for manual download. Never fetch them server-side.
"""
import json
import re
import urllib.request
from urllib.parse import urlencode, quote, urlsplit
from app.providers.text import config, NoRedirect
from app.services.chapters import ChapterError

REMOTE = ("kling", "seedance")
KLING_BASE = "https://api-singapore.klingai.com"
SEEDANCE_URL = "https://ark.cn-beijing.volces.com/api/v3/contents/generations/tasks"
KLING_MODEL = "kling-4.0-flash"


def profile(name):
    if name == "kling":
        model, key, minimum = KLING_MODEL, config("KLING_VIDEO_API_KEY"), 3
    elif name == "seedance":
        model, key, minimum = config("SEEDANCE_VIDEO_MODEL"), config("SEEDANCE_VIDEO_API_KEY"), 4
    else:
        raise ValueError("unknown remote video provider")
    valid = bool(re.fullmatch(r"[a-zA-Z0-9_.:-]{1,120}", model))
    return dict(name=name,model=model if valid else "",minimum=minimum,maximum=15,
                configured=bool(valid and key and config("N2F_ALLOW_VIDEO_CLOUD")=="1"))


def check(name, seconds, reference_id, saved_model=None):
    p=profile(name)
    if not p["configured"] or saved_model is not None and p["model"] != saved_model:
        raise ChapterError(409,"VIDEO_DISABLED","视频云端渠道未启用、未配置或模型已变化")
    if reference_id is not None:
        raise ChapterError(422,"TEXT_ONLY","本版云端适配仅文生视频，不会上传参考素材")
    if not p["minimum"] <= seconds <= p["maximum"]:
        raise ChapterError(422,"VIDEO_DURATION",f"此渠道目标时长为 {p['minimum']}–{p['maximum']} 整数秒")
    return p


class ProviderFault(Exception):
    """Do not retain the response body, key, signed URL or raw exception."""


def transport(name,url,payload=None):
    key=config("KLING_VIDEO_API_KEY" if name=="kling" else "SEEDANCE_VIDEO_API_KEY")
    try:
        request=urllib.request.Request(url,
            data=json.dumps(payload,ensure_ascii=False).encode("utf-8") if payload is not None else None,
            headers={"Authorization":"Bearer "+key,"Content-Type":"application/json"})
        with urllib.request.build_opener(urllib.request.ProxyHandler({}),NoRedirect()).open(request,timeout=35) as res:
            raw=res.read(1_000_001)
        if len(raw)>1_000_000:
            raise ValueError
        result=json.loads(raw)
        if not isinstance(result,dict):
            raise ValueError
        return result
    except Exception:
        raise ProviderFault("供应商请求失败或响应异常；请在平台核对任务及费用，禁止自动重试提交") from None


def identifier(value):
    if not isinstance(value,str) or not re.fullmatch(r"[a-zA-Z0-9_.:-]{1,150}", value):
        raise ProviderFault("供应商任务标识无效，请到平台核对")
    return value


def safe_url(url):
    # Only user-initiated navigation to a supplier/CDN domain, never server fetch.
    if not isinstance(url,str) or len(url)>8192 or any(ord(c)<33 for c in url):
        return None
    try:
        p=urlsplit(url)
        host=p.hostname or ""
        suffixes=("volces.com","volcengine.com","klingai.com","inkwai.com","kwai.net","kwai.com","kling.ai")
        if (p.scheme=="https" and not p.username and not p.password and p.port in (None,443)
                and any(host==s or host.endswith("."+s) for s in suffixes)):
            return url
    except ValueError:
        pass
    return None


def decode(name, response, remote_id=None, external_id=None, poll=False):
    try:
        if name=="kling":
            if response["code"]!=0:
                raise ValueError
            if poll:
                rows=response["data"]
                item=next(r for r in rows if (r["id"]==remote_id if remote_id else r.get("external_id")==external_id))
            else:
                item=response["data"]
            status={"submitted":"remote_queued","processing":"remote_running",
                    "succeeded":"remote_ready","failed":"failed"}[item["status"]]
            result_id=identifier(item["id"])
            url=next((v.get("watermark_url") or v.get("url") for v in item.get("outputs",[]) if v.get("type")=="video"),None)
        else:
            result_id=identifier(response["id"])
            status={"queued":"remote_queued","running":"remote_running","succeeded":"remote_ready",
                    "failed":"failed","expired":"failed","cancelled":"failed"}[response["status"]] if poll or "status" in response else "remote_queued"
            url=(response.get("content") or {}).get("video_url")
        if remote_id is not None and result_id!=remote_id:
            raise ValueError
        return result_id,status,safe_url(url) if status=="remote_ready" else None
    except (KeyError,TypeError,ValueError,StopIteration,AttributeError):
        raise ProviderFault("供应商响应无法识别，请到平台核对任务及费用") from None


def submit(name,model,local_id,prompt,seconds):
    # Model, duration, scope and consent are validated before this function.
    if name=="kling":
        payload={"prompt":prompt,"settings":{"resolution":"720p","aspect_ratio":"16:9","duration":seconds},
                 "options":{"external_task_id":str(local_id),"watermark_info":{"enabled":True}}}
        result=transport(name,KLING_BASE+"/text-to-video/"+KLING_MODEL,payload)
    else:
        payload={"model":model,"content":[{"type":"text","text":prompt}],
                 "duration":seconds,"resolution":"720p","ratio":"16:9",
                 "generate_audio":False,"watermark":True}
        result=transport(name,SEEDANCE_URL,payload)
    return decode(name,result)


def poll(name,remote_id,local_id):
    if name=="kling":
        query={"task_ids":identifier(remote_id)} if remote_id else {"external_task_ids":str(local_id)}
        result=transport(name,KLING_BASE+"/tasks?"+urlencode(query))
    else:
        result=transport(name,SEEDANCE_URL+"/"+quote(identifier(remote_id),safe=""))
    return decode(name,result,remote_id,str(local_id),poll=True)
