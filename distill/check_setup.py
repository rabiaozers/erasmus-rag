"""Before the experiment: is there a CUDA GPU, and is the student model downloaded?
    python -m distill.check_setup
"""
import torch
from huggingface_hub import snapshot_download

from distill.common import STUDENT_BASE

if __name__ == "__main__":
    if torch.cuda.is_available():
        props = torch.cuda.get_device_properties(0)
        print(f"torch {torch.__version__} | GPU: {props.name}, {props.total_memory / 2**30:.1f} GB")
    else:
        print(f"torch {torch.__version__} | NO CUDA GPU: the data steps work, training would be very slow on the CPU")
    print("student model ready:", snapshot_download(STUDENT_BASE))
