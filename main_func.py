import random

import DPIA_param
from General import DPDataPerSymbolCycle, random_fill_symbol, llcp_with_llei_set
from File_RW import DPFileParser, USB4_Tunneled_Packet_Dummy_Packer, DP_Packet_Packer, DP_FINISH_Packer, DP_PreInfo_Packer
from LLCP_Packet_Packer import LLCP_Packet_Packer, ACT_Set
from Control_and_Data_Packet_Packer import Control_and_Data_Packet_Packer
from Data_Packet_Packer import Data_Packet_Packer
from PR import handle_PR
from ALPM_Packet_Packer import ALPM_Packet_Packer

def control_and_data_packet_output_cond(dpdata, acc_time_slot, acc_pkt_length, target_pkt_length, control_symbol_type, output_flag=False):
    if dpdata is None or acc_time_slot == 128 or dpdata.llcp_flag == 1:
       return True
    if (acc_pkt_length == target_pkt_length - 4) and dpdata.control_flag == 0 and control_symbol_type is not None:
        return True
    if (acc_pkt_length >= target_pkt_length):
        return True
    return False

def data_packet_output_cond(dpdata, acc_time_slot, acc_pkt_length, target_pkt_length, output_flag=False):
    if dpdata is None or acc_time_slot == 128 or dpdata.llcp_flag == 1:
        return True
    if (acc_pkt_length == target_pkt_length - 4) and dpdata.control_flag == 1:
        return True
    if acc_pkt_length >= target_pkt_length:
        return True
    return False

def main_func_(filename, write='w'):
    parser = DPFileParser(filename)
    no_rate_control_fileptr = open(DPIA_param.tunneled_pkt_filename_wo_rate_control, write)

    # for llcp tunneling
    first_frame = 1
    allocated_time_slot = parser.alloc_pbn
    print(allocated_time_slot)

    # for control and data packet tunneling
    control_symbol_type = None

    # for general tunneling
    dpdata_buffer = []
    acc_time_slot = 0
    acc_pkt_length = 0
    control_and_data_packet_flag = 0  # 0: Data Packet, 1: Control and Data Packet
    enterPacker = 0

    # for random packet length
    target_pkt_length = 252
    if DPIA_param.random_pkt_length == 1:
        target_pkt_length = 4 * random.randint(DPIA_param.min_pkt_length // 4, DPIA_param.max_pkt_length // 4)

    # for rate control
    dp_total_cycles = 0
    usb_total_cycles = 0
    dp_link_rate = parser.lclk_rate
    dp_lane_num = parser.lane_num
    dp_bandwidth_efficiency = 0.9671
    dp_symbol_period = (1.0/dp_link_rate)*32*(4.0/dp_lane_num) / dp_bandwidth_efficiency # in second
    usb_symbol_period = DPIA_param.usb_symbol_period

    # for pkt delay at DPOA
    min_pkt_delay = int(DPIA_param.min_delay * (dp_symbol_period / usb_symbol_period))
    max_pkt_delay = int(DPIA_param.max_delay * (dp_symbol_period / usb_symbol_period))

    # for ACT set
    allocated_time_slot_begin = allocated_time_slot

    # for new dp data (when ACT set is enabled or PR is enabled)
    fileptr_new_dpdata = None
    output_new_dpdata = DPIA_param.set_ACT or DPIA_param.PR_en
    if output_new_dpdata:
        fileptr_new_dpdata = open(DPIA_param.new_dpdata_filename, "w")
    arr_new_dpdata = []

    fileptr_new_dpdata_PR_dummy = None
    if DPIA_param.PR_en:
        fileptr_new_dpdata_PR_dummy = open(DPIA_param.new_dpdata_PR_dummy_filename, "w")
    arr_new_dpdata_PR_dummy = []

    print('DP link rate: {} Gbps, lane num: {}, symbol period: {} s'.format(dp_link_rate/1e9, dp_lane_num, dp_symbol_period))
    print('USB link rate: {} Gbps, lane num: {}, symbol period: {} s'.format(DPIA_param.usb_link_rate, DPIA_param.usb_lane_num, usb_symbol_period))

    dpdata = parser.ReadOneDataPerSymbolCycle()
    while dpdata is not None:
        # Handle LLCP packets, for ALPM,  LLCP may occurs in the middle of a frame -> Need to output stream data before handling LLCP
        if dpdata.llcp_flag == 1:
            if dpdata.ControlSymbolType() != 'LLCP_MARKER':
                print("Error: LLCP flag is set but control symbol is {}".format(dpdata.ControlSymbolType()))
                return
            
            # Need to output the stream data before handling LLCP
            if control_and_data_packet_flag == 1 and len(dpdata_buffer) > 0:
                Control_and_Data_Packet_Packer(dpdata_buffer, acc_pkt_length, no_rate_control_fileptr)
                del dpdata_buffer[:]
            elif control_and_data_packet_flag == 0 and len(dpdata_buffer) > 0:
                Data_Packet_Packer(dpdata_buffer, no_rate_control_fileptr)
                del dpdata_buffer[:]

            dpdata_buffer.append(dpdata)
            for _ in range(3):
                dpdata = parser.ReadOneDataPerSymbolCycle()
                if dpdata.control_flag == 1 and dpdata.ControlSymbolType() == 'AVF':
                    print('Find AVF in LLCP.')
                if dpdata is not None:
                    dpdata_buffer.append(dpdata)
            # Set ACT bit
            if DPIA_param.set_ACT != 0:
                if allocated_time_slot < 64:
                    dpdata_buffer, allocated_time_slot = ACT_Set(dpdata_buffer, allocated_time_slot)
            # Write new dpdata (LLCP) to file
            if output_new_dpdata:
                for dpdata in dpdata_buffer:
                    arr_new_dpdata.append(dpdata)
            if DPIA_param.PR_en:
                for dpdata in dpdata_buffer:
                    arr_new_dpdata_PR_dummy.append(dpdata)

            if DPIA_param.rate_control == 1:
                dp_total_cycles = parser.total_cycles - 1  # -1 for the last dpdata which is not included in the packet
                
                dp_time = dp_total_cycles * dp_symbol_period
                # Calculate how many USB packets need to be packed to match or exceed dp_time
                import math
                required_usb_cycles = int(math.ceil(dp_time / usb_symbol_period)) - int(usb_total_cycles)
                if required_usb_cycles > 0:
                    if DPIA_param.random_delay == 1:
                        required_usb_cycles += min_pkt_delay
                    elif DPIA_param.random_delay == 2:
                        required_usb_cycles += random.randint(min_pkt_delay, max_pkt_delay)
                    for _ in range(required_usb_cycles):
                        USB4_Tunneled_Packet_Dummy_Packer(no_rate_control_fileptr)
                    usb_total_cycles += required_usb_cycles
                usb_total_cycles += acc_pkt_length/4 + 1    # +1 for packet header
            LLCP_Packet_Packer(dpdata_buffer, parser.llcp_gap_counter if not first_frame else 0, allocated_time_slot, no_rate_control_fileptr)
            parser.reset_llcpGapCounter()
            first_frame = 0
            enterPacker = 1
            del dpdata_buffer[:]

        # Unallocated time slots
        elif dpdata.timeslot >= allocated_time_slot:
            acc_time_slot += 1
        else:
            # if dpdata.timeslot < allocated_time_slot and dpdata.timeslot >= allocated_time_slot_begin:
            #     dpdata = random_fill_symbol(dpdata)
            acc_time_slot += 1
            if dpdata.control_flag == 1:
                dpdata_buffer.append((dpdata.ControlSymbolType(), 1))
            else:
                dpdata_buffer.append((dpdata.lane0, 0))
                dpdata_buffer.append((dpdata.lane1, 0))
                dpdata_buffer.append((dpdata.lane2, 0))
                dpdata_buffer.append((dpdata.lane3, 0))
            # new dp file
            if output_new_dpdata:
                arr_new_dpdata.append(dpdata)
            if DPIA_param.PR_en:
                import copy
                tmp_dpdata = copy.deepcopy(dpdata)
                if dpdata.control_flag == 1 and dpdata.ControlSymbolType() == 'AVF':
                    tmp_dpdata.lane0, tmp_dpdata.lane1, tmp_dpdata.lane2, tmp_dpdata.lane3 = 0, 0, 0, 0
                    tmp_dpdata.control_flag, tmp_dpdata.llcp_flag = 0, 0
                arr_new_dpdata_PR_dummy.append(tmp_dpdata)

            if control_and_data_packet_flag == 0: # Now is Data Packet
                # Control symbol    -> Need to pack as a Control and Data Packet
                if dpdata.control_flag == 1:
                    control_and_data_packet_flag = 1
                    if(len(dpdata_buffer) > 1):
                        acc_pkt_length += 4 # add Data TU Header
                    control_symbol_type = dpdata.ControlSymbolType()
                    acc_pkt_length += 4     # add Control TU
                # Data symbol   -> Continue as Data Packet
                else:      
                    acc_pkt_length += 16
            elif control_and_data_packet_flag == 1: # Now is Control and Data Packet
                # Control symbol
                if dpdata.control_flag == 1:
                    if control_symbol_type != dpdata.ControlSymbolType():
                        acc_pkt_length += 4 # add Control TU Header
                        control_symbol_type = dpdata.ControlSymbolType()
                # Data symbol
                else:
                    if control_symbol_type is not None:
                        acc_pkt_length += 4 # add TU Header
                    acc_pkt_length += 16
                    control_symbol_type = None

        
        if dpdata.llcp_flag != 1:
            # Get new dp data
            dpdata = parser.ReadOneDataPerSymbolCycle()

            # New allocate time slot in DPIA cmodel
            if dpdata is not None and dpdata.timeslot < allocated_time_slot and dpdata.timeslot >= allocated_time_slot_begin:
                dpdata = random_fill_symbol(dpdata)
            
            elif dpdata is not None and DPIA_param.PR_en and parser.total_cycles == parser.arr_dummy_line_count[parser.num_replaced_dummy]:
                if not (dpdata.control_flag == 1 and dpdata.ControlSymbolType() == 'AVF'):
                    dpdata.lane0, dpdata.lane1, dpdata.lane2, dpdata.lane3 = 0, 0, 0, 0
                    dpdata.control_flag, dpdata.llcp_flag = 0, 0

                parser.num_replaced_dummy += 1
                if parser.num_replaced_dummy >= len(parser.arr_dummy_line_count):
                    print('All dummy symbols have been replaced (main func).')
                    parser.num_replaced_dummy = len(parser.arr_dummy_line_count) - 1
                

            # Check if need to insert dummy USB lines
            if DPIA_param.rate_control == 1:
                if (control_and_data_packet_flag == 1 and control_and_data_packet_output_cond(dpdata, acc_time_slot, acc_pkt_length, target_pkt_length, control_symbol_type)) or (control_and_data_packet_flag == 0 and data_packet_output_cond(dpdata, acc_time_slot, acc_pkt_length, target_pkt_length)):
                    dp_total_cycles = parser.total_cycles - 1  # -1 for the last dpdata which is not included in the packet
                    
                    dp_time = dp_total_cycles * dp_symbol_period
                    # Calculate how many USB packets need to be packed to match or exceed dp_time
                    import math
                    required_usb_cycles = int(math.ceil(dp_time / usb_symbol_period)) - int(usb_total_cycles)
                    if required_usb_cycles > 0:
                        if DPIA_param.random_delay == 1:
                            required_usb_cycles += min_pkt_delay
                        elif DPIA_param.random_delay == 2:
                            required_usb_cycles += random.randint(min_pkt_delay, max_pkt_delay)
                        for _ in range(required_usb_cycles):
                            USB4_Tunneled_Packet_Dummy_Packer(no_rate_control_fileptr)
                        usb_total_cycles += required_usb_cycles
                    usb_total_cycles += acc_pkt_length/4 + 1    # +1 for packet header

            # Check if need to output a packet
            if control_and_data_packet_flag == 1 and control_and_data_packet_output_cond(dpdata, acc_time_slot, acc_pkt_length, target_pkt_length, control_symbol_type):
                tmp_dpdata_buffer = []
                if acc_pkt_length > target_pkt_length:
                    diff = (acc_pkt_length - target_pkt_length)/4
                    dpdata_buffer, tmp_dpdata_buffer = dpdata_buffer[:int(len(dpdata_buffer)-diff)], dpdata_buffer[int(len(dpdata_buffer)-diff):]
                    for _, data_type in tmp_dpdata_buffer:
                        if data_type == 1:
                            print('\nOccur in C & D Packer, origin length: {}, target_length: {}'.format(acc_pkt_length, target_pkt_length))
                            print('dpdata_buffer:', dpdata_buffer)
                            print('tmp_dpdata_buffer:', tmp_dpdata_buffer)
                            exit()
                    acc_pkt_length = target_pkt_length

                # print('Control: ', acc_time_slot, acc_pkt_length)
                Control_and_Data_Packet_Packer(dpdata_buffer, acc_pkt_length, no_rate_control_fileptr)
                del dpdata_buffer[:]
                dpdata_buffer = tmp_dpdata_buffer
                enterPacker = 1
            elif control_and_data_packet_flag == 0 and data_packet_output_cond(dpdata, acc_time_slot, acc_pkt_length, target_pkt_length):
                tmp_dpdata_buffer = []
                if acc_pkt_length > target_pkt_length:
                    dpdata_buffer, tmp_dpdata_buffer = dpdata_buffer[:target_pkt_length/4], dpdata_buffer[target_pkt_length/4:]
                    for _, data_type in tmp_dpdata_buffer:
                        if data_type == 1:
                            print('\nOccur in D Packer, origin length: {}, target_length: {}'.format(acc_pkt_length, target_pkt_length))
                            print('dpdata_buffer:', dpdata_buffer)
                            print('tmp_dpdata_buffer:', tmp_dpdata_buffer)
                    acc_pkt_length = target_pkt_length
                # print('Data:    ', acc_time_slot, acc_pkt_length)
                Data_Packet_Packer(dpdata_buffer, no_rate_control_fileptr)
                del dpdata_buffer[:]
                dpdata_buffer = tmp_dpdata_buffer
                enterPacker = 1
        else:
            dpdata = parser.ReadOneDataPerSymbolCycle()
            if dpdata is not None and dpdata.timeslot < allocated_time_slot and dpdata.timeslot >= allocated_time_slot_begin:
                dpdata = random_fill_symbol(dpdata)
            elif dpdata is not None and DPIA_param.PR_en and parser.total_cycles == parser.arr_dummy_line_count[parser.num_replaced_dummy]:
                if not (dpdata.control_flag == 1 and dpdata.ControlSymbolType() == 'AVF'):
                    dpdata.lane0, dpdata.lane1, dpdata.lane2, dpdata.lane3 = 0, 0, 0, 0
                    dpdata.control_flag, dpdata.llcp_flag = 0, 0

                parser.num_replaced_dummy += 1
                if parser.num_replaced_dummy >= len(parser.arr_dummy_line_count):
                    print('All dummy symbols have been replaced (main func else).')
                    parser.num_replaced_dummy = len(parser.arr_dummy_line_count) - 1
                

        # Reset some variables after outputting a packet
        if enterPacker == 1:
            acc_time_slot = 0 if len(dpdata_buffer) == 0 else 1
            acc_pkt_length = 4 * len(dpdata_buffer)
            control_and_data_packet_flag = 0
            control_symbol_type = None
            enterPacker = 0

            if DPIA_param.random_pkt_length == 1:
                target_pkt_length = 4 * random.randint(DPIA_param.min_pkt_length // 4, DPIA_param.max_pkt_length // 4)
            else:
                target_pkt_length = 252

            for _, data_type in dpdata_buffer:
                if data_type == 1:
                    print('Warning: control symbol in the buffer after packet output.')
                    print(dpdata_buffer)
                    break
    
    def ProcessNewDPData(arr_new_dpdata, fileptr_new_dpdata):
        current_timeslot = 0
        llcp = 0
        if len(arr_new_dpdata) > 0 and fileptr_new_dpdata is not None:
            DP_PreInfo_Packer(parser, fileptr_new_dpdata)
            for dpdata in arr_new_dpdata:
                while current_timeslot != dpdata.timeslot:
                    DP_Packet_Packer(0, 0, 0, 0, 0, 0, current_timeslot, fileptr_new_dpdata)
                    current_timeslot = (current_timeslot + 1) % 64
                if dpdata.llcp_flag == 1:
                    llcp = 4
                if llcp == 0:
                    current_timeslot = (current_timeslot + 1) % 64
                else:
                    llcp -= 1
                DP_Packet_Packer(dpdata.lane0, dpdata.lane1, dpdata.lane2, dpdata.lane3, dpdata.control_flag, dpdata.llcp_flag, dpdata.timeslot, fileptr_new_dpdata)
            while current_timeslot != 0:
                DP_Packet_Packer(0, 0, 0, 0, 0, 0, current_timeslot, fileptr_new_dpdata)
                current_timeslot = (current_timeslot + 1) % 64
            DP_FINISH_Packer(fileptr_new_dpdata)
            
    ProcessNewDPData(arr_new_dpdata, fileptr_new_dpdata)
    ProcessNewDPData(arr_new_dpdata_PR_dummy, fileptr_new_dpdata_PR_dummy)

    if DPIA_param.PR_en:
        print('Total replaced {} AVF symbols.'.format(parser.num_replaced_AVF))

def main_func(filename):
    if not DPIA_param.ALPM_en:
        main_func_(filename, write='w')
    elif DPIA_param.ALPM_en:
        # First dp data
        main_func_(DPIA_param.first_alpm_dpdata_filename, write='w')

        # LLCP with LLEI set
        LLCP_with_LLEI = llcp_with_llei_set()
        LLCP_Packet_Packer(LLCP_with_LLEI, 0, 0, open(DPIA_param.tunneled_pkt_filename_wo_rate_control, "a"), comment='LLCP(LLEI set)')

        # Sleep and Wake ALPM packets
        ALPM_Packet_Packer(sleep=True, fileptr=open(DPIA_param.tunneled_pkt_filename_wo_rate_control, "a"))
        for _ in range(DPIA_param.ALPM_sleep_duration):
            USB4_Tunneled_Packet_Dummy_Packer(open(DPIA_param.tunneled_pkt_filename_wo_rate_control, "a"))
        ALPM_Packet_Packer(sleep=False, fileptr=open(DPIA_param.tunneled_pkt_filename_wo_rate_control, "a"))

        # Second dp data
        main_func_(DPIA_param.second_alpm_dpdata_filename, write='a')