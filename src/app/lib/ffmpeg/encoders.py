ENCODERS = ("h264_nvenc", "libx264")

PART_ARGS = {
    "libx264": ["-c:v", "libx264", "-preset", "veryfast", "-crf", "17"],
    "h264_nvenc": ["-c:v", "h264_nvenc", "-preset", "p4", "-rc", "vbr", "-cq", "17", "-b:v", "0"],
}
FINAL_ARGS = {
    "libx264": ["-c:v", "libx264", "-preset", "medium", "-crf", "20", "-maxrate", "10M", "-bufsize", "20M",
                "-profile:v", "high"],
    "h264_nvenc": ["-c:v", "h264_nvenc", "-preset", "p6", "-tune", "hq", "-rc", "vbr", "-cq", "21", "-b:v", "0",
                   "-maxrate", "10M", "-bufsize", "20M", "-profile:v", "high", "-spatial-aq", "1"],
}
