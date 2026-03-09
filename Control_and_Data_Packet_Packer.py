from General import DPDataPerSymbolCycle
from File_RW import USB4_Tunneled_Packet_Header_Packer, USB4_Tunneled_Packet_Payload_Packer
from config import PDF_CONTROL_AND_DATA_PACKET, SUPP_ID, RSVD, HOPID
import DPIA_param

def TU_Header_Packer(TU_type, count=0, control_symbol='', fileptr=None):
    control_types = {
        'BS': 0x02,
        'EOC': 0x03,
        'SE': 0x05,
        'SS': 0x06,
        'SF': 0x07,
        'BE': 0x08,
        'VCPF': 0x09,
        'AVF': 0x0b
    }
    control_type = None
    if TU_type == 0:
        control_type = 0x00
    else:
        control_type = control_types.get(control_symbol, 0x00)
    
    comment = ''
    if DPIA_param.debug_mode == 1:
        if TU_type == 0:
            comment = 'DATA_TU with {} data symbols'.format(count)
        else:
            comment = 'CONTROL_TU with {} {}'.format(count, control_symbol)
    USB4_Tunneled_Packet_Payload_Packer((count&0xFF)<<8 | (((TU_type^0b1)&0x1)<<7) | (control_type&0xF), fileptr=fileptr, comment=comment)

def Control_and_Data_Packet_Packer(arr_dpdata_int, length, fileptr):
    USB4_Tunneled_Packet_Header_Packer(PDF=PDF_CONTROL_AND_DATA_PACKET, SuppID=SUPP_ID, Rsvd=RSVD, HopID=HOPID, Length=length, fileptr=fileptr, comment='Control and Data Packet with length {}'.format(length))
    current_TU_type = None
    last_control_symbol = None
    start_idx, end_idx = 0, len(arr_dpdata_int)-1
    for i in range(len(arr_dpdata_int)):
        dpdata_int, dpdata_type = arr_dpdata_int[i]
        if dpdata_type != current_TU_type:
            if current_TU_type is not None:
                if current_TU_type == 0: # constructing Data TU but met control symbol -> output the previous Data TU
                    TU_Header_Packer(TU_type=0, count=end_idx-start_idx+1, fileptr=fileptr)
                    for j in range(start_idx, end_idx+1):
                        USB4_Tunneled_Packet_Payload_Packer(arr_dpdata_int[j][0], fileptr=fileptr)
                elif current_TU_type == 1: # constructing Data TU but met data symbol -> output the previous Control TU
                    TU_Header_Packer(TU_type=1, count=end_idx-start_idx+1, control_symbol=arr_dpdata_int[start_idx][0], fileptr=fileptr)
            start_idx, end_idx = i, i
            current_TU_type = dpdata_type
            if current_TU_type == 1:
                last_control_symbol = dpdata_int            
        elif dpdata_type == current_TU_type:
            if current_TU_type == 0:
                end_idx = i
            elif current_TU_type == 1:
                if dpdata_int == last_control_symbol:
                    end_idx = i
                else:
                    TU_Header_Packer(TU_type=1, count=end_idx-start_idx+1, control_symbol=arr_dpdata_int[start_idx][0], fileptr=fileptr)
                    start_idx, end_idx = i, i
                    last_control_symbol = dpdata_int
                    # print(last_control_symbol, start_idx, end_idx)
    
    if end_idx != len(arr_dpdata_int)-1:
        print("Error in Control_and_Data_Packet_Packer: end_idx does not point to the last element at last.")
    elif current_TU_type == 0:
        TU_Header_Packer(TU_type=0, count=end_idx-start_idx+1, fileptr=fileptr)
        for j in range(start_idx, end_idx+1):
            USB4_Tunneled_Packet_Payload_Packer(arr_dpdata_int[j][0], fileptr=fileptr)
    else:
        TU_Header_Packer(TU_type=1, count=end_idx-start_idx+1, control_symbol=arr_dpdata_int[start_idx][0], fileptr=fileptr)
    

