# File Format
'''
mst_en
st_count
lclk_rate
lane_num
sscg_en sscg_amp sscg_freq
hdcp_en hdcp_fail_mode
llcp_fail_mode llcp_fail_count
lane0_skew lane1_skew lane2_skew lane3_skew
lane0_bit_skew lane1_bit_skew lane2_bit_skew lane3_bit_skew
scram_dis
alloc_pbn
hdcp_enc_stream
pixel_rate
interlace vtotal_even
bpc com_format
vtotal htotal vstart hstart vsw hsw vheight hwidth
daisy_lane_num
daisy_clk_rate
daisy_chain_alloc_pbn
<lane0(32b hex)> <lane1(32b hex)> <lane2(32b hex)> <lane3(32b hex)> <control> <llcp> <stream_number> <unused0> <unused1> <timeslot>
...
'''

import DPIA_param
from General import DPDataPerSymbolCycle, USBDataPerCycle, make_dp_ControlSymbol
from PR import handle_PR

class DPFileParser:
    def __init__(self, filename):
        self.filename = filename
        self.fileptr = open(filename, 'r')
        self.mst_en = int(self.fileptr.readline().strip())
        self.st_count = int(self.fileptr.readline().strip())
        self.lclk_rate = int(self.fileptr.readline().strip())
        self.lane_num = int(self.fileptr.readline().strip())
        self.sscg_en, self.sscg_amp, self.sscg_freq = map(int, self.fileptr.readline().strip().split())
        self.hdcp_en, self.hdcp_fail_mode = map(int, self.fileptr.readline().strip().split())
        self.llcp_fail_mode, self.llcp_fail_count = map(int, self.fileptr.readline().strip().split())
        self.lane_skews = list(map(int, self.fileptr.readline().strip().split()))
        self.lane_bit_skews = list(map(int, self.fileptr.readline().strip().split()))
        self.scram_dis = int(self.fileptr.readline().strip())
        self.alloc_pbn = int(self.fileptr.readline().strip())
        self.hdcp_enc_stream = int(self.fileptr.readline().strip())
        self.pixel_rate = int(self.fileptr.readline().strip())
        self.interlace, self.vtotal_even = map(int, self.fileptr.readline().strip().split())
        self.bpc, self.com_format = map(int, self.fileptr.readline().strip().split())
        self.vtotal, self.htotal, self.vstart, self.hstart, self.vsw, self.hsw, self.vheight, self.hwidth = map(int, self.fileptr.readline().strip().split())
        self.daisy_lane_num = int(self.fileptr.readline().strip())
        self.daisy_clk_rate = int(self.fileptr.readline().strip())
        self.daisy_chain_alloc_pbn = int(self.fileptr.readline().strip())

        self.llcp_gap_counter = 0
        self.total_cycles = 0

        if DPIA_param.PR_en:
            print('PR is enabled,  replacing dummy data with AVF.')
            self.arr_AVF_line_count, self.arr_dummy_line_count = handle_PR()
            self.arr_AVF_line_count.sort()
            self.arr_dummy_line_count.sort()
            self.num_replaced_AVF = 0
            self.num_replaced_dummy = 0
            print('Total {} AVF symbols.'.format(len(self.arr_AVF_line_count)))
    
    def ReadOneDataPerSymbolCycle(self):
        self.llcp_gap_counter += 1
        self.total_cycles += 1
        line = self.fileptr.readline()
        if line.strip():
            values = line.strip().split()
            phase = values[8]
            if phase == 'FINISH':
                return None
            lane0, lane1, lane2, lane3 = [int(v, 16) for v in values[0:4]]
            control_flag, llcp_flag, stream_number = map(int, values[4:7])
            timeslot = int(values[9])

            if DPIA_param.PR_en and self.total_cycles == self.arr_AVF_line_count[self.num_replaced_AVF]:
                if control_flag or llcp_flag:
                    print('Warning: Control or LLCP is marked as AVF (line: {}).'.format(self.total_cycles))
                # elif lane0 != 0 or lane1 != 0 or lane2 != 0 or lane3 != 0:
                #     print('Warning: Non-zero data is marked as AVF (line: {}).'.format(self.total_cycles))    
                else:
                    AVF = make_dp_ControlSymbol(0b1011)
                    control_flag, llcp_flag = 1, 0
                    lane0, lane1, lane2, lane3 = AVF, AVF, AVF, AVF
                    self.num_replaced_AVF += 1
                    if self.num_replaced_AVF >= len(self.arr_AVF_line_count):
                        print('All AVF symbols have been replaced.')
                        self.num_replaced_AVF = len(self.arr_AVF_line_count) - 1
            
            return DPDataPerSymbolCycle(lane0, lane1, lane2, lane3, control_flag, llcp_flag, stream_number, timeslot)
        else:
            return None
    
    def reset_llcpGapCounter(self):
        self.llcp_gap_counter = 0

def cal_hec(header):
    # HEC params
    HEC_POLY = 0x07
    HEC_INIT = 0x00
    HEC_XOROUT = 0x55
    hec = HEC_INIT
    for i in range(0, 32, 8):
        byte = (header >> (24-i)) & 0xFF
        hec = (hec ^ byte) & 0xFF
        for j in range(8):
            hec = (hec << 1) ^ (HEC_POLY if (hec & 0x80) else 0)
    hec ^= HEC_XOROUT
    return hec & 0xFF

def USB4_Tunneled_Packet_Header_Packer(PDF=0, SuppID=0, Rsvd=0, HopID=0, Length=0, fileptr=None, comment=''):
    # PDF: 31:28
    # SuppID: 27
    # Rsvd: 26:23
    # HopID: 22:16
    # Length: 15:8
    # HEC: 7:0 (to be calculated)
    # Output Format: <31:24> <23:16> <15:8> <7:0>
    header = (PDF & 0xF) << 28 | (SuppID & 0x1) << 27 | (Rsvd & 0xF) << 23 | (HopID & 0x7F) << 16 | (Length & 0xFF) << 8
    header |= (cal_hec(header) & 0xFF)

    if fileptr is not None:
        if DPIA_param.debug_mode == 1:
            fileptr.write('{:02X} {:02X} {:02X} {:02X} {:02X} {:02X} {}\n'.format(1, 1, (header >> 24) & 0xFF, (header >> 16) & 0xFF, (header >> 8) & 0xFF, header & 0xFF, comment))
        else:
            fileptr.write('{:02X} {:02X} {:02X} {:02X} {:02X} {:02X}\n'.format(1, 1, (header >> 24) & 0xFF, (header >> 16) & 0xFF, (header >> 8) & 0xFF, header & 0xFF))

def USB4_Tunneled_Packet_Payload_Packer(data, fileptr=None, comment=''):
    if fileptr is not None:
        if DPIA_param.debug_mode == 1:
            fileptr.write('{:02X} {:02X} {:02X} {:02X} {:02X} {:02X} {}\n'.format(1, 0, (data >> 24) & 0xFF, (data >> 16) & 0xFF, (data >> 8) & 0xFF, data & 0xFF, comment))
        else:
            fileptr.write('{:02X} {:02X} {:02X} {:02X} {:02X} {:02X}\n'.format(1, 0, (data >> 24) & 0xFF, (data >> 16) & 0xFF, (data >> 8) & 0xFF, data & 0xFF))

def USB4_Tunneled_Packet_Dummy_Packer(fileptr=None, comment=''):
    if fileptr is not None:
        if DPIA_param.debug_mode == 1:
            fileptr.write('{:02X} {:02X} {:02X} {:02X} {:02X} {:02X} {}\n'.format(0, 0, 0, 0, 0, 0, comment))
        else:
            fileptr.write('{:02X} {:02X} {:02X} {:02X} {:02X} {:02X}\n'.format(0, 0, 0, 0, 0, 0))

class USBFileParser:
    def __init__(self, filename):
        self.filename = filename
        self.fileptr = open(filename, 'r')
    
    def ReadOneDataPerCycle(self):
        line = self.fileptr.readline()
        if line.strip():
            values = line.strip().split()
            valid, header, B0, B1, B2, B3 = [int(v, 16) for v in values[:6]]
            return USBDataPerCycle(valid, header, B0, B1, B2, B3)
        else:
            return None

def DP_Packet_Packer(lane0, lane1, lane2, lane3, control, llcp, timeslot, fileptr):
    fileptr.write('{:08X} {:08X} {:08X} {:08X} {:2x} {:2x} {:3x} {:9.3f} {:9} {:5}\n'.format(
            lane0, lane1, lane2, lane3, control, llcp, 0, 0.000, 'PHASE0', timeslot))

def DP_FINISH_Packer(fileptr):
    fileptr.write('{:08X} {:08X} {:08X} {:08X} {:2x} {:2x} {:3x} {:9.3f} {:9} {:5}\n'.format(
            0, 0, 0, 0, 2, 2, 2, 0.000, 'FINISH', 0))
    
def DP_PreInfo_Packer(parser, fileptr):
    fileptr.write('{}\n'.format(parser.mst_en))
    fileptr.write('{}\n'.format(parser.st_count))
    fileptr.write('{}\n'.format(parser.lclk_rate))
    fileptr.write('{}\n'.format(parser.lane_num))
    fileptr.write('{} {} {}\n'.format(parser.sscg_en, parser.sscg_amp, parser.sscg_freq))
    fileptr.write('{} {}\n'.format(parser.hdcp_en, parser.hdcp_fail_mode))
    fileptr.write('{} {}\n'.format(parser.llcp_fail_mode, parser.llcp_fail_count))
    fileptr.write('{}\n'.format(' '.join(map(str, parser.lane_skews))))
    fileptr.write('{}\n'.format(' '.join(map(str, parser.lane_bit_skews))))
    fileptr.write('{}\n'.format(parser.scram_dis))
    fileptr.write('{}\n'.format(parser.alloc_pbn))
    fileptr.write('{}\n'.format(parser.hdcp_enc_stream))
    fileptr.write('{}\n'.format(parser.pixel_rate))
    fileptr.write('{} {}\n'.format(parser.interlace, parser.vtotal_even))
    fileptr.write('{} {}\n'.format(parser.bpc, parser.com_format))
    fileptr.write('{} {} {} {} {} {} {} {}\n'.format(parser.vtotal, parser.htotal, parser.vstart, parser.hstart, parser.vsw, parser.hsw, parser.vheight, parser.hwidth))
    fileptr.write('{}\n'.format(parser.daisy_lane_num))
    fileptr.write('{}\n'.format(parser.daisy_clk_rate))
    fileptr.write('{}\n'.format(parser.daisy_chain_alloc_pbn))