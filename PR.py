import DPIA_param
from General import DPDataPerSymbolCycle, sdp_databytes, make_dp_ControlSymbol

class DPFileParser_forPR:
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

        self.total_cycles = 0
    
    def ReadOneDataPerSymbolCycle(self):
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
            return DPDataPerSymbolCycle(lane0, lane1, lane2, lane3, control_flag, llcp_flag, stream_number, timeslot)
        else:
            return None

class UpdateRegion:
    def __init__(self, x, y, width, height):
        self.x = x
        self.y = y
        self.width = width
        self.height = height
    def inside(self, px, py):
        return self.x <= px < self.x + self.width and self.y <= py < self.y + self.height

def parse_dpfile_to_stream(filename):
    parser = DPFileParser_forPR(filename)
    num_stream = parser.st_count
    allocated_timeslots = parser.alloc_pbn

    streams = [[] for _ in range(num_stream)]
    line_count = 0

    dpdata = parser.ReadOneDataPerSymbolCycle()
    line_count += 1
    while dpdata is not None:
        while dpdata.llcp_flag == 0 and dpdata.timeslot >= allocated_timeslots:
            dpdata = parser.ReadOneDataPerSymbolCycle()
            line_count += 1
            if dpdata is None:
                break

        if dpdata is not None and dpdata.llcp_flag == 1:
            for _ in range(3):
                dpdata = parser.ReadOneDataPerSymbolCycle()
                line_count += 1
                if dpdata is None:
                    break
        elif dpdata is not None and dpdata.llcp_flag == 0:
            if not (dpdata.control_flag == 1 and dpdata.ControlSymbolType()=='VCPF'):
                stream_number = dpdata.stream_number
                streams[stream_number-1].append((dpdata, line_count))

        dpdata = parser.ReadOneDataPerSymbolCycle()
        line_count += 1
        
        if dpdata is None:
            print('End of file reached. Total lines read:', line_count)
            break
    return streams, parser

def print_stream(stream, parser):
    bpc = parser.bpc
    vtotal, htotal = parser.vtotal, parser.htotal
    vheight, hwidth = parser.vheight, parser.hwidth
    vcount = 1
    print('VTotal*HTotal: {}*{}'.format(vtotal, htotal))
    print('VHeight*HWidth: {}*{}'.format(vheight, hwidth))
    print('bpc:', bpc)

    data_count = 0
    sf_count = 0
    avf_count = 0
    for dpdata, line_count in stream:
        if dpdata.control_flag == 1 and (dpdata.ControlSymbolType() != 'SF' and dpdata.ControlSymbolType() != 'AVF'):
            if data_count > 0: 
                print 'Data({}) '.format(data_count),
                data_count = 0
            elif sf_count > 0:
                print 'SF({}) '.format(sf_count),
                sf_count = 0
            elif avf_count > 0:
                print 'AVF({}) '.format(avf_count),
                avf_count = 0
            if dpdata.ControlSymbolType() == 'BS':
                print('\n-------------------BS, New Scan Line({:2d})------------------- line_count: {}'.format(vcount, line_count))
                vcount = vcount + 1 if vcount < vtotal else 1
            else:
                print '{}(1) '.format(dpdata.ControlSymbolType()),
        elif dpdata.control_flag == 1 and dpdata.ControlSymbolType() == 'SF':
            if data_count > 0:
                print 'Data({}) '.format(data_count),
                data_count = 0
            elif avf_count > 0:
                print 'AVF({}) '.format(avf_count),
                avf_count = 0
            sf_count += 1
        elif dpdata.control_flag == 1 and dpdata.ControlSymbolType() == 'AVF':
            if data_count > 0:
                print 'Data({}) '.format(data_count),
                data_count = 0
            elif sf_count > 0:
                print 'SF({}) '.format(sf_count),
                sf_count = 0
            avf_count += 1
        elif dpdata.control_flag == 0:
            if sf_count > 0:
                print 'SF({}) '.format(sf_count),
                sf_count = 0
            elif avf_count > 0:
                print 'AVF({}) '.format(avf_count),
                avf_count = 0
            data_count += 1

def handle_MSA(sdp_content):
    htotal = (((sdp_content[0].lane0 >> 24) & 0xFF) << 8) | ((sdp_content[1].lane0 >> 0) & 0xFF)
    vtotal = (((sdp_content[1].lane0 >> 8) & 0xFF) << 8) | ((sdp_content[1].lane0 >> 16) & 0xFF)
    hstart = (((sdp_content[0].lane1 >> 24) & 0xFF) << 8) | ((sdp_content[1].lane1 >> 0) & 0xFF)
    vstart = (((sdp_content[1].lane1 >> 8) & 0xFF) << 8) | ((sdp_content[1].lane1 >> 16) & 0xFF)
    hsp_hsw = (((sdp_content[1].lane0 >> 24) & 0xFF) << 8) | ((sdp_content[2].lane0 >> 0) & 0xFF)
    vsp_vsw = (((sdp_content[1].lane1 >> 24) & 0xFF) << 8) | ((sdp_content[2].lane1 >> 0) & 0xFF)
    hsw = hsp_hsw & 0x7FFF
    hsp, hsw = (hsp_hsw >> 15) & 0x1, hsp_hsw & 0x7FFF
    vsp, vsw = (vsp_vsw >> 15) & 0x1, vsp_vsw & 0x7FFF
    hwidth = (((sdp_content[0].lane2 >> 24) & 0xFF) << 8) | ((sdp_content[1].lane2 >> 0) & 0xFF)
    vheight = (((sdp_content[1].lane2 >> 8) & 0xFF) << 8) | ((sdp_content[1].lane2 >> 16) & 0xFF)
    vfreq = (sdp_content[0].lane3 & 0xFFFF) << 16 | (sdp_content[1].lane3 & 0xFF) << 8 | (sdp_content[1].lane3 << 8) & 0xFF
    misc0 = (sdp_content[1].lane3 >> 16) & 0xFF
    misc1 = (sdp_content[1].lane3 >> 24) & 0xFF
    # print('MSA packet details:')
    # print('    VTOTAL, HTOTAL: {} {}'.format(vtotal, htotal))
    # print('    VHEIGHT, HWIDTH: {} {}'.format(vheight, hwidth))
    # print('    VSTART, HSTART: {} {}'.format(vstart, hstart))
    # print('    VSP, VSW: {} {}'.format(vsp, vsw))
    # print('    HSP, HSW: {} {}'.format(hsp, hsw))
    # print('    VFreq:', vfreq)
    return


def handle_VSC(sdp_content):
    db = sdp_databytes(sdp_content, 19)
    pr_state = db[1] & 0x1
    crc_valid = (db[1] >> 2) & 0x1
    update_RFB = (db[1] >> 3) & 0x1
    update_region_upper_left_x = (db[9] << 8) | db[8]
    update_region_width = (db[11] << 8) | db[10]
    update_region_upper_left_y = (db[13] << 8) | db[12]
    update_region_height = (db[15] << 8) | db[14]
    # print('VSC packet details:')
    # print('  PR State:', pr_state)
    # print('  CRC Valid:', crc_valid)
    # print('  Update RFB:', update_RFB)
    # print('  Update Region Upper Left X:', update_region_upper_left_x)
    # print('  Update Region Width:', update_region_width)
    # print('  Update Region Upper Left Y:', update_region_upper_left_y)
    # print('  Update Region Height:', update_region_height)
    # print('')
    return UpdateRegion(update_region_upper_left_x, update_region_upper_left_y, update_region_width, update_region_height)

def handle_sdp(sdp_buffer):
    if len(sdp_buffer) < 3:
        print('SDP buffer is too short to be a valid SDP...')
        return
    if sdp_buffer[0].ControlSymbolType() == 'SS' and sdp_buffer[1].ControlSymbolType() == 'SS' and sdp_buffer[-1].ControlSymbolType() == 'SE':
        sdp_content = sdp_buffer[2:-1]
        handle_MSA(sdp_content)
    elif sdp_buffer[0].ControlSymbolType() == 'SS' and sdp_buffer[-1].ControlSymbolType() == 'SE':
        sdp_content = sdp_buffer[1:-1]
        pkt_type = sdp_content[0].lane1 & 0xFF
        if pkt_type == 0x07:
            region = handle_VSC(sdp_content)
            return region
    return None

def parse_stream(stream, parser):
    # Video Config
    bpc, com_format = parser.bpc, parser.com_format
    vtotal, htotal = parser.vtotal, parser.htotal
    vheight, hwidth = parser.vheight, parser.hwidth
    if com_format == 0 or com_format == 2:  # RGB or YCbCr444
        bpp = bpc * 3
    elif com_format == 1:                   # YCbCr422
        bpp = bpc * 2
    else:                                   # Y_Only
        bpp = bpc

    # for distinguish VBlank/HBlank/Active Video
    vertical_blanking = 0 # 0: VBlank, 1: Display
    horizontal_blanking = 0 # 0: HBlank, 1: Active Video [0 when in VBlank]
    read_vbid = 0
    num_frames = 0

    # for counting symbols
    vertical_counter = 0 # unit: scan line count
    horizontal_symbol_counter = 0 # unit: pixel count
    horizontal_active_symbol_counter = 0
    num_SF = 0

    # for VSC (and MSA as well)
    sdp_buffer = []
    last_symbol = None
    arr_update_region = []
    arr_AVF_line_count = []
    tmp_arr_AVF_line_count = []
    arr_dummy_line_count = []
    in_update_region = False
    symbol_in_update_region = False
    
    for dpdata, line_count in stream:
        if dpdata.control_flag == 1 and dpdata.ControlSymbolType() == 'BS':
            vertical_counter = (vertical_counter % vtotal) + 1
            if vertical_counter == 1:
                arr_update_region = []
                num_frames += 1
                # print('Symbols replaced with AVF: {}'.format(len(arr_AVF_line_count)-last_length))
                last_length = len(arr_AVF_line_count)
            horizontal_symbol_counter = 0
            horizontal_blanking = 1
            read_vbid = 1
            num_SF = 0
            # if vertical_counter > vtotal-vheight:
            #     print('New scan line, which is in HBlank. Vertical counter: {}'.format(vertical_counter))
            # else:
            #     print('New scan line, which is in VBlank. Vertical counter: {}'.format(vertical_counter))
            if in_update_region == False and len(tmp_arr_AVF_line_count) > 0:
                arr_AVF_line_count.extend(tmp_arr_AVF_line_count)
            tmp_arr_AVF_line_count = []
            in_update_region = False
            continue
        if vertical_counter > vtotal-vheight:
            vertical_blanking = 0
        else:
            vertical_blanking = 1
        
        if read_vbid == 1:
            read_vbid = 0
            continue
        
        horizontal_symbol_counter += 1
        # VBlank or HBlank
        if vertical_blanking == 1 or (vertical_blanking == 0 and horizontal_blanking == 1):
            if dpdata.control_flag == 1 and dpdata.ControlSymbolType() == 'SS':
                if len(sdp_buffer) == 0 or not (last_symbol.control_flag == 1 and last_symbol.ControlSymbolType() == 'SS'):
                    sdp_buffer.append([dpdata])  # Start of new MSA/SDP
                else:
                    sdp_buffer[-1].append(dpdata)
            elif len(sdp_buffer) > 0:
                if not (dpdata.control_flag == 1 and dpdata.ControlSymbolType() == 'BE'):
                    sdp_buffer[-1].append(dpdata)
                    if dpdata.control_flag == 1 and dpdata.ControlSymbolType() == 'SE':
                        region = handle_sdp(sdp_buffer[-1])
                        if region is not None:
                            arr_update_region.append(region)
                        sdp_buffer = sdp_buffer[:-1]
                else:
                    horizontal_blanking = 0
            elif dpdata.control_flag == 1 and dpdata.ControlSymbolType() == 'SF':
                pass
            elif (vertical_blanking == 0 and horizontal_blanking == 1) and (dpdata.control_flag == 1 and dpdata.ControlSymbolType() == 'BE'):
                # print('BE... Start Active Region')
                horizontal_blanking = 0
                horizontal_active_symbol_counter = 0
            else: # Not expect symbol
                if vertical_blanking == 1:
                    print('Unexpected symbol in VBlank. Symbol: {:08X} {:08X} {:08X} {:08X} control={}'.format(
                        dpdata.lane0, dpdata.lane1, dpdata.lane2, dpdata.lane3, dpdata.control_flag
                    ))
                elif vertical_blanking == 0:
                    print('Unexpected symbol in HBlank. Symbol: {:08X} {:08X} {:08X} {:08X} control={}'.format(
                        dpdata.lane0, dpdata.lane1, dpdata.lane2, dpdata.lane3, dpdata.control_flag
                    ))
        elif vertical_blanking == 0 and horizontal_blanking == 0:
            # Verify if in update region
            # Mark the line count as AVF if it's not in the update region
            horizontal_active_symbol_counter += 1
            if dpdata.control_flag == 1 and dpdata.ControlSymbolType() == 'SF':
                num_SF += 1
                continue
            import math
            tmp_bpp = bpp * 4
            total_bits = 128 * (horizontal_active_symbol_counter - num_SF)
            first_pixel = int(math.floor((total_bits-128) / tmp_bpp) * 4 + 1)
            last_pixel = int(math.ceil(total_bits * 1.0 / tmp_bpp)) * 4
            vertical_active_line_counter = vertical_counter - (vtotal - vheight)

            # in_update_region = False
            symbol_in_update_region = False
            for region in arr_update_region:
                for current_pixel in range(first_pixel, last_pixel+1): # pixel number starts from 1
                    if region.inside(current_pixel-1, vertical_active_line_counter-1): # pixel coordinate starts from (0,0)
                        in_update_region = True
                        symbol_in_update_region = True
                        break
            if not in_update_region:
                tmp_arr_AVF_line_count.append(line_count)
            if not symbol_in_update_region:
                arr_dummy_line_count.append(line_count)
        last_symbol = dpdata
    
    if in_update_region == False and len(tmp_arr_AVF_line_count) > 0:
        arr_AVF_line_count.extend(tmp_arr_AVF_line_count)
    
    print('Total frames:', num_frames)
    print('Number of AVF: {}, Number of dummy: {}'.format(len(arr_AVF_line_count), len(arr_dummy_line_count)))
    print('Number of update regions:', len(arr_update_region))
    return arr_AVF_line_count, arr_dummy_line_count

def handle_PR():
    filename = DPIA_param.dpdata_filename
    streams, parser = parse_dpfile_to_stream(filename)
    arr_AVF_line_count = []
    arr_dummy_line_count = []
    for i, stream in enumerate(streams):
        print('Stream {}:'.format(i))
        tmp_arr_AVF_line_count, tmp_arr_dummy_line_count = parse_stream(stream, parser)
        arr_AVF_line_count.extend(tmp_arr_AVF_line_count)
        arr_dummy_line_count.extend(tmp_arr_dummy_line_count)

    return arr_AVF_line_count, arr_dummy_line_count

if __name__ == '__main__':
    filename = DPIA_param.dpdata_filename
    filename = '../../data/dp/mst_data_new.txt'
    streams, parser = parse_dpfile_to_stream(filename)
    print_stream(streams[0], parser)