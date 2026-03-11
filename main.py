import os
import random

if os.environ.get('PYTHONHASHSEED') != '0':
    os.environ['PYTHONHASHSEED'] = '0'
    import sys
    os.execv(sys.executable, ['python'] + sys.argv)

import DPIA_param

def init_random_environment(seed):
    random.seed(seed)

if __name__ == "__main__":
    if DPIA_param.deterministic_seed_enable == 1:
        init_random_environment(DPIA_param.global_random_seed)

    from main_func import main_func
    input_filename = DPIA_param.dpdata_filename
    main_func(input_filename)