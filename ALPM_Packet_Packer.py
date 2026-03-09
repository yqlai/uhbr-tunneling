from General import DPDataPerSymbolCycle
from File_RW import USB4_Tunneled_Packet_Header_Packer, USB4_Tunneled_Packet_Payload_Packer
from config import PDF_ALPM_PACKET, SUPP_ID, RSVD, HOPID

def ALPM_Packet_Packer(sleep, fileptr):
    length = 4
    type_field = 0x01
    sr_count = 0x00
    sleep_wake_field = 0x01 if sleep else 0x00
    alpm_payload = (type_field & 0xFF) << 24 | (sr_count & 0x7FFFFF) << 1 | (sleep_wake_field & 0x1)
    
    USB4_Tunneled_Packet_Header_Packer(PDF=PDF_ALPM_PACKET, SuppID=SUPP_ID, Rsvd=RSVD, HopID=HOPID, Length=length, fileptr=fileptr, comment='ALPM Packet')
    USB4_Tunneled_Packet_Payload_Packer(alpm_payload, fileptr=fileptr)