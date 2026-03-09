from General import DPDataPerSymbolCycle
from File_RW import USB4_Tunneled_Packet_Header_Packer, USB4_Tunneled_Packet_Payload_Packer
from config import PDF_DATA_PACKET, SUPP_ID, RSVD, HOPID

def Data_Packet_Packer(arr_dpdata_int, fileptr):
    length = len(arr_dpdata_int) * 4
    USB4_Tunneled_Packet_Header_Packer(PDF=PDF_DATA_PACKET, SuppID=SUPP_ID, Rsvd=RSVD, HopID=HOPID, Length=length, fileptr=fileptr, comment='Data Packet with length {}'.format(length))
    for dpdata_int, dpdata_type in arr_dpdata_int:
        if dpdata_type == 1:
            # print(arr_dpdata_int)
            raise ValueError("Data packet should not contain control symbols. Here is {}".format(dpdata_int))
        USB4_Tunneled_Packet_Payload_Packer(dpdata_int, fileptr=fileptr)