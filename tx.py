import random
import DPIA_param

def make_data(fileptr, timeslot, zero=0):
    if zero == 0:
        rand_nums = [random.randint(0, 0xFFFFFFFF) for _ in range(4)]
        fileptr.write('{:08X} {:08X} {:08X} {:08X} {:2x} {:2x} {:3x} {:9.3f} {:9} {:5}\n'.format(
            rand_nums[0], rand_nums[1], rand_nums[2], rand_nums[3], 0, 0, 0, 0.000, 'PHASE0', timeslot))
    elif zero == 1:
        fileptr.write('{:08X} {:08X} {:08X} {:08X} {:2x} {:2x} {:3x} {:9.3f} {:9} {:5}\n'.format(
            0x00000000, 0x00000000, 0x00000000, 0x00000000, 0, 0, 0, 0.000, 'PHASE0', timeslot))

def make_control(fileptr, timeslot, control_symbol):
    control_symbols = {
        'BS': 0b0010,
        'BE': 0b1000,
        'EOC': 0b0011,
        'VCPF': 0b1001,
        'SE': 0b0101,
        'LLCP_MARKER': 0b1010,
        'SS': 0b0110,
        'ACF': 0b1011,
        'SF': 0b0111
    }
    if control_symbol in control_symbols:
        symbol = control_symbols[control_symbol] & 0xF
        inverse_symbol = (~symbol) & 0xF
        representation = inverse_symbol<<24 | symbol<<16 | inverse_symbol<<8 | symbol
        fileptr.write('{:08X} {:08X} {:08X} {:08X} {:2x} {:2x} {:3x} {:9.3f} {:9} {:5}\n'.format(
            representation, representation, representation, representation, 1, 0, 0, 0.000, 'PHASE0', timeslot))

def tx(fileptr, allocated_slots):
    # Write config at first
    fileptr.write('0\n')
    fileptr.write('1\n')
    fileptr.write('13500000000\n')
    fileptr.write('4\n')
    fileptr.write('0 5 33000\n')
    fileptr.write('0 1\n')
    fileptr.write('0 3\n')
    fileptr.write('0 0 0 0\n')
    fileptr.write('0 0 0 0\n')
    fileptr.write('0\n')
    fileptr.write('{}\n'.format(allocated_slots))
    fileptr.write('1\n')
    fileptr.write('2800000000\n')
    fileptr.write('0 0\n')
    fileptr.write('8 1\n')
    fileptr.write('22 1000 2 20 4 15 8 800\n')
    fileptr.write('4\n')
    fileptr.write('13500000000\n')
    fileptr.write('56\n')

    count = 0
    num_frames = 5
    for frame in range(num_frames):
        # Transmit LLCP packet
        fileptr.write('{:08X} {:08X} {:08X} {:08X} {:2x} {:2x} {:3x} {:9.3f} {:9} {:5}\n'.format(0xf50af50a, 0xf50af50a, 0xf50af50a, 0xf50af50a, 1, 1, 0, 0.000, 'LLCP', 0))
        fileptr.write('{:08X} {:08X} {:08X} {:08X} {:2x} {:2x} {:3x} {:9.3f} {:9} {:5}\n'.format(0x00000000, 0x00000000, 0x00000000, 0x00000000, 0, 0, 0, 0.000, 'LS1', 0))
        fileptr.write('{:08X} {:08X} {:08X} {:08X} {:2x} {:2x} {:3x} {:9.3f} {:9} {:5}\n'.format(0x00000000, 0x00000000, 0x00000000, 0x00000000, 0, 0, 0, 0.000, 'LS2', 0))
        fileptr.write('{:08X} {:08X} {:08X} {:08X} {:2x} {:2x} {:3x} {:9.3f} {:9} {:5}\n'.format(0x531f0000, 0x531f0000, 0x531f0000, 0x531f0000, 0, 0, 0, 0.000, 'LS3', 0))

        num_MTP = 1024
        control_symbol_list = ['BS', 'BE', 'EOC', 'VCPF', 'SE', 'SS', 'ACF', 'SF']
        control_symbol_loc = 15
        control_symbol_prob = 0.15
        for MTP in range(num_MTP):
            num_timeslot = 64
            for timeslot in range(num_timeslot):
                count += 1
                # if count > 18 and False:
                #     return
                if timeslot < allocated_slots:
                    if random.random() < control_symbol_prob:
                        make_control(fileptr, timeslot, random.choice(control_symbol_list))
                    else:
                        make_data(fileptr, timeslot, zero=0)
                else:
                    make_data(fileptr, timeslot, zero=1)

if __name__ == "__main__":
    with open(DPIA_param.dpdata_filename, 'w') as f:
        allocated_slots = 35
        tx(f, allocated_slots)
                