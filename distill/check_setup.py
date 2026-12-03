"""Before the experiment: is there a CUDA GPU, and is the student model downloaded?
    python -m distill.check_setup
"""
import platform
import sys

import torch
from huggingface_hub import snapshot_download

from distill.common import STUDENT_BASE

if __name__ == "__main__":
    print(f"Python {platform.python_version()} ({sys.executable})")
    print(f"torch {torch.__version__}, built for CUDA: {torch.version.cuda or 'no (CPU build)'}")
    if torch.cuda.is_available():
        props = torch.cuda.get_device_properties(0)
        print(f"GPU OK: {props.name}, {props.total_memory / 2**30:.1f} GB")
    else:
        print("NO CUDA GPU: the data steps work, but training needs the CUDA build of PyTorch (distill-0-gpu.bat)")
    print("student model ready:", snapshot_download(STUDENT_BASE))
