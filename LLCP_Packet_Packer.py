from General import DPDataPerSymbolCycle
from File_RW import USB4_Tunneled_Packet_Header_Packer, USB4_Tunneled_Packet_Payload_Packer
from config import PDF_LLCP_PACKET, SUPP_ID, RSVD, HOPID
import DPIA_param
import random

def ACT_Set(arr_dpdata, allocated_slots):
    ACT = arr_dpdata[1].lane0 & 0b1
    if ACT == 1:
        print('Warning: ACT is already set in the input DP data.')
    if allocated_slots == 64 or random.random() > DPIA_param.set_ACT_prob:
        return arr_dpdata, allocated_slots
    timeslot_increment = 0
    if DPIA_param.set_ACT == 1:
        timeslot_increment = DPIA_param.min_increment
    elif DPIA_param.set_ACT == 2:
        timeslot_increment = random.randint(DPIA_param.min_increment, DPIA_param.max_increment)
    allocated_slots = min(allocated_slots+timeslot_increment, 64)
    arr_dpdata[1].lane0 = arr_dpdata[1].lane0 | 0b1
    arr_dpdata[1].lane1 = arr_dpdata[1].lane1 | 0b1
    arr_dpdata[1].lane2 = arr_dpdata[1].lane2 | 0b1
    arr_dpdata[1].lane3 = arr_dpdata[1].lane3 | 0b1
    return arr_dpdata, allocated_slots

def LLCP_Packet_Packer(arr_dpdata, llcp_gap_counter, allocated_slots, fileptr, comment=None):
    ACT = arr_dpdata[1].lane0 & 0b1
    HEI = (arr_dpdata[1].lane0 >> 1) & 0b1
    LLEI = (arr_dpdata[1].lane0 >> 2) & 0b1
    ECF = ((arr_dpdata[1].lane0 >> 16) & 0xFFFF) | ((arr_dpdata[2].lane0 & 0xFFFFFFFF) << 16) | ((arr_dpdata[3].lane0 & 0xFFFF) << 48)
    LVP0 = (arr_dpdata[3].lane0 >> 16) & 0xFFFF
    LVP1 = (arr_dpdata[3].lane1 >> 16) & 0xFFFF
    LVP2 = (arr_dpdata[3].lane2 >> 16) & 0xFFFF
    LVP3 = (arr_dpdata[3].lane3 >> 16) & 0xFFFF

    if DPIA_param.debug_mode == 1 and comment is not None:
        USB4_Tunneled_Packet_Header_Packer(PDF=PDF_LLCP_PACKET, SuppID=SUPP_ID, Rsvd=RSVD, HopID=HOPID, Length=0x1c, fileptr=fileptr, comment=comment)
    else:
        USB4_Tunneled_Packet_Header_Packer(PDF=PDF_LLCP_PACKET, SuppID=SUPP_ID, Rsvd=RSVD, HopID=HOPID, Length=0x1c, fileptr=fileptr)
    print(llcp_gap_counter)
    USB4_Tunneled_Packet_Payload_Packer((llcp_gap_counter&0x1FFFF)<<8 | (allocated_slots&0xFF), fileptr=fileptr)
    USB4_Tunneled_Packet_Payload_Packer(((ECF&0xFF)<<16) | LLEI<<2 | HEI<<1 | ACT, fileptr=fileptr)
    USB4_Tunneled_Packet_Payload_Packer((ECF>>16)&0xFFFFFFFF, fileptr=fileptr)
    USB4_Tunneled_Packet_Payload_Packer((LVP0&0xFFFF)<<16 | (ECF>>48)&0xFFFF, fileptr=fileptr)
    USB4_Tunneled_Packet_Payload_Packer((LVP1&0xFFFF)<<16 | (ECF>>48)&0xFFFF, fileptr=fileptr)
    USB4_Tunneled_Packet_Payload_Packer((LVP2&0xFFFF)<<16 | (ECF>>48)&0xFFFF, fileptr=fileptr)
    USB4_Tunneled_Packet_Payload_Packer((LVP3&0xFFFF)<<16 | (ECF>>48)&0xFFFF, fileptr=fileptr)
