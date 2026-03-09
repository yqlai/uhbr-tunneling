from config import PDF_CONTROL_AND_DATA_PACKET, PDF_DATA_PACKET, PDF_LLCP_PACKET, SUPP_ID, RSVD, HOPID
import random

class DPDataPerSymbolCycle:
    def __init__(self, lane0, lane1, lane2, lane3, control_flag, llcp_flag, stream_number, timeslot):
        self.lane0 = lane0
        self.lane1 = lane1
        self.lane2 = lane2
        self.lane3 = lane3
        self.control_flag = control_flag
        self.llcp_flag = llcp_flag
        self.stream_number = stream_number
        self.timeslot = timeslot

    def __repr__(self):
        return ("DPDataPerSymbolCycle(lane0={lane0}, lane1={lane1}, lane2={lane2}, lane3={lane3}, "
            "control_flag={control_flag}, llcp_flag={llcp_flag}, stream_number={stream_number}, timeslot={timeslot})"
            .format(
                lane0=self.lane0,
                lane1=self.lane1,
                lane2=self.lane2,
                lane3=self.lane3,
                control_flag=self.control_flag,
                llcp_flag=self.llcp_flag,
                stream_number=self.stream_number,
                timeslot=self.timeslot
            ))

    def ControlSymbolType(self):
        if self.control_flag == 0:
            return None
        control_symbol = self.lane0 & 0xf
        symbol_types = {
            0b0010: "BS",           # 2
            0b1000: "BE",           # 8
            0b0011: "EOC",          # 3
            0b1001: "VCPF",         # 9
            0b0101: "SE",           # 5
            0b1010: "LLCP_MARKER",  # 10
            0b0110: "SS",           # 6
            0b1011: "AVF",          # 11
            0b0111: "SF"            # 7
        }
        reserved_phy_sync = {0b0000, 0b0001, 0b0100, 0b1100}
        if control_symbol in symbol_types:
            return symbol_types[control_symbol]
        elif control_symbol in reserved_phy_sync:
            return "RESERVED_PHY_SYNC"
        else:
            return "RESERVED"

class USBDataPerCycle:
    def __init__(self, valid, header, byte0, byte1, byte2, byte3):
        self.valid = valid & 0x1
        self.header = header & 0x1
        self.byte0 = byte0 & 0xFF # Bit[24:31]
        self.byte1 = byte1 & 0xFF # Bit[16:23]
        self.byte2 = byte2 & 0xFF # Bit[8:15]
        self.byte3 = byte3 & 0xFF # Bit[0:7]

        self.data32 = (self.byte0 << 24) | (self.byte1 << 16) | (self.byte2 << 8) | self.byte3

    def __repr__(self):
        return('USBDataPerCycle(Valid={valid}, Header={header}, Byte0={byte0}, Byte1={byte1}, Byte2={byte2}, Byte3={byte3})'
               .format(
                   valid=self.valid,
                   header=self.header,
                   byte0=self.byte0,
                   byte1=self.byte1,
                   byte2=self.byte2,
                   byte3=self.byte3
               ))

    def verify_fec(self):
        pass

    def get_length(self):
        if self.header == 0:
            return None
        elif self.header == 1:
            return (self.byte2) & 0xFF
    
    def get_pkt_type(self):
        pdf = 0
        if self.header == 0:
            return None
        pdf = (self.byte0 >> 4) & 0xF
        if pdf == PDF_LLCP_PACKET:
            return 0
        elif pdf == PDF_CONTROL_AND_DATA_PACKET:
            return 1
        elif pdf == PDF_DATA_PACKET:
            return 2
        return None

def make_dp_ControlSymbol(controlsymbolvalue):
    lsb = (0b0000 << 4 | (controlsymbolvalue & 0xF)) & 0xFF
    lsb_inv = ~lsb & 0xFF
    return (lsb_inv << 24) | (lsb << 16) | (lsb_inv << 8) | lsb

def random_fill_symbol(dpdata):
    gen_control = random.randint(0, 1)
    if gen_control == 1:
        dpdata.control_flag = 1
        dpdata.llcp_flag = 0
        ctrl_value = random.choice([0b0010, 0b1000, 0b0011, 0b1001, 0b0101, 0b0110, 0b0111])
        dpdata.lane0 = make_dp_ControlSymbol(ctrl_value)
        dpdata.lane1 = make_dp_ControlSymbol(ctrl_value)
        dpdata.lane2 = make_dp_ControlSymbol(ctrl_value)
        dpdata.lane3 = make_dp_ControlSymbol(ctrl_value)
    else:
        dpdata.control_flag = 0
        dpdata.llcp_flag = 0
        dpdata.lane0 = random.getrandbits(32)
        dpdata.lane1 = random.getrandbits(32)
        dpdata.lane2 = random.getrandbits(32)
        dpdata.lane3 = random.getrandbits(32)
    return dpdata

def llcp_with_llei_set():
    arr_dpdata = []
    llei = 1 << 2
    arr_dpdata.append(DPDataPerSymbolCycle(0, 0, 0, 0, 1, 1, 0, 0))
    arr_dpdata.append(DPDataPerSymbolCycle(llei, llei, llei, llei, 0, 0, 0, 0))
    arr_dpdata.append(DPDataPerSymbolCycle(0, 0, 0, 0, 0, 0, 0, 0))
    arr_dpdata.append(DPDataPerSymbolCycle(0, 0, 0, 0, 0, 0, 0, 0))
    return arr_dpdata

def sdp_databytes(sdp_content, num_db):
    # content[0]: (DB1, DB0, 0, HB0) (DB5, DB4, 0, HB1) (DB9, DB8, 0, HB2) (DB13, DB12, 0, HB3)
    # content[1]: (DB16, 0, DB3, DB2) (DB20, 0, DB7, DB6) (DB24, 0, DB11, DB10) (DB28, 0, DB15, DB14)
    # content[2]: (0, DB19, DB18, DB17) (0, DB23, DB22, DB21) (0, DB27, DB26, DB25) (0, DB31, DB30, DB29)
    db = []
    if num_db > 0:
        db.append((sdp_content[0].lane0 >> 16) & 0xFF)
    if num_db > 1:
        db.append((sdp_content[0].lane0 >> 24) & 0xFF)
    if num_db > 2:
        db.append((sdp_content[1].lane0 >> 0) & 0xFF)
    if num_db > 3:
        db.append((sdp_content[1].lane0 >> 8) & 0xFF)
    if num_db > 4:
        db.append((sdp_content[0].lane1 >> 16) & 0xFF)
    if num_db > 5:
        db.append((sdp_content[0].lane1 >> 24) & 0xFF)
    if num_db > 6:
        db.append((sdp_content[1].lane1 >> 0) & 0xFF)
    if num_db > 7:
        db.append((sdp_content[1].lane1 >> 8) & 0xFF)
    if num_db > 8:
        db.append((sdp_content[0].lane2 >> 16) & 0xFF)
    if num_db > 9:
        db.append((sdp_content[0].lane2 >> 24) & 0xFF)
    if num_db > 10:
        db.append((sdp_content[1].lane2 >> 0) & 0xFF)
    if num_db > 11:
        db.append((sdp_content[1].lane2 >> 8) & 0xFF)
    if num_db > 12:
        db.append((sdp_content[0].lane3 >> 16) & 0xFF)
    if num_db > 13:
        db.append((sdp_content[0].lane3 >> 24) & 0xFF)
    if num_db > 14:
        db.append((sdp_content[1].lane3 >> 0) & 0xFF)
    if num_db > 15:
        db.append((sdp_content[1].lane3 >> 8) & 0xFF)
    if num_db > 16:
        db.append((sdp_content[1].lane0 >> 24) & 0xFF)
    if num_db > 17:
        db.append((sdp_content[2].lane0 >> 0) & 0xFF)
    if num_db > 18:
        db.append((sdp_content[2].lane0 >> 8) & 0xFF)
    if num_db > 19:
        db.append((sdp_content[2].lane0 >> 16) & 0xFF)
    if num_db > 20:
        db.append((sdp_content[1].lane1 >> 24) & 0xFF)
    if num_db > 21:
        db.append((sdp_content[2].lane1 >> 0) & 0xFF)
    if num_db > 22:
        db.append((sdp_content[2].lane1 >> 8) & 0xFF)
    if num_db > 23:
        db.append((sdp_content[2].lane1 >> 16) & 0xFF)
    if num_db > 24:
        db.append((sdp_content[1].lane2 >> 24) & 0xFF)
    if num_db > 25:
        db.append((sdp_content[2].lane2 >> 0) & 0xFF)
    if num_db > 26:
        db.append((sdp_content[2].lane2 >> 8) & 0xFF)
    if num_db > 27:
        db.append((sdp_content[2].lane2 >> 16) & 0xFF)
    if num_db > 28:
        db.append((sdp_content[1].lane3 >> 24) & 0xFF)
    if num_db > 29:
        db.append((sdp_content[2].lane3 >> 0) & 0xFF)
    if num_db > 30:
        db.append((sdp_content[2].lane3 >> 8) & 0xFF)
    if num_db > 31:
        db.append((sdp_content[2].lane3 >> 16) & 0xFF)
    return db
