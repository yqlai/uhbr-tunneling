debug_mode = 1

# Randomization setting
deterministic_seed_enable = 1
global_random_seed = 42

# filename setting
dpdata_filename = '../../data/dp/mst_data.txt'
tunneled_pkt_filename_wo_rate_control = "../../data/usb/tunneled_pkt_no_rate_control.txt"

# rate control setting
rate_control = 1                                                # 0: no rate control; 1: with rate control
usb_link_rate = 40                                              # unit: Gbps
usb_lane_num = 2                                                # 1 or 2
usb_symbol_period = (32.0/(usb_link_rate*1e9))/usb_lane_num           # unit: second
# dp_link_rate is in dp file                                    # unit: second
# dp_lane_num is in dp file                                     # unit: second
# dp_symbol_period = (1.0/dp_link_rate)*32*(4.0/dp_lane_num)    # unit: second
random_delay = 2                                                # 0: no delay; 1: with constant delay which is min_delay, 2: with random delay
min_delay = 4                                                   # unit: # of DP clock cycles, will be transferred to USB clock cycles after reading dp file
max_delay = 2207                                                # unit: # of DP clock cycles, will be transferred to USB clock cycles after reading dp file
# Worst case delay jitter = (DPIA Jitter) + (USB4 Delay Jitter) = 2207 (dp LS cycles) = 2207 * (dp_symbol_period/usb_symbol_period) (USB clock cycles)
# DPIA Jitter = 2 MTPs (1 Lane) + 2 PHY SYNC + Max 128b/132b FEC Cycles = (4*2*64) + 2 + 18 = 532
# USB4 Delay Jitter = (((5 Hops * 2 * 260Bytes * 8) * (USB4 UI) / (32 * UHBR20 UI) + (6 Hops * tTunneledPacketJitter / (32 * UHBR20 UI))
# USB UI = 0.1ns, UHBR20 UI = 1 / 20Gbps = 0.05ns

# random packet length setting
random_pkt_length = 1                                           # 0: fixed packet length; 1: random packet length
min_pkt_length = 160
max_pkt_length = 252

# ACT setting
set_ACT = 0                                                     # 0: no ACT set; 1: ACT set with constant increment on allocated time slot(min_increment); 2: ACT set with random increment on allocated time slot
set_ACT_prob = 0.6                                              # probability to set ACT
min_increment = 1                                               # unit: # of time slots
max_increment = 4                                               # unit: # of time slots
new_dpdata_filename = '../../data/dp/mst_data_new.txt'
new_dpdata_PR_dummy_filename = '../../data/dp/mst_data_new_PR_dummy.txt'

# Panel Replay setting
PR_en = 0
bpp = 8

# Aux-less ALPM setting
ALPM_en = 1
ALPM_sleep_duration = 1000                                      # unit: # of USB4 cycles
first_alpm_dpdata_filename = '../../data/dp/mst_data.txt'
second_alpm_dpdata_filename = '../../data/dp/mst_data.txt'
