import re
def parse_payment(text:str):
    nums=re.findall(r"\\d+", text or "")
    return (nums[0], int(nums[1])) if len(nums)>=2 else None
