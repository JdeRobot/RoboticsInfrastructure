#!/bin/bash

# Function to get the GPU device path based on vendor priority
get_gpu_device() {
    preferred_vendor=$1
    # Default vendor priority: NVIDIA > AMD > Intel > Microsoft (NVIDIA in disguise on WSL)
    priority=(nvidia amd intel microsoft)

    # If a preferred vendor is provided, prioritize it
    if [ -n "$preferred_vendor" ]; then
        priority=("$preferred_vendor")
    fi

    # Get GPU information
    gpu_list=$(lspci -nn -D| grep -E "VGA|3D controller")
    echo "GPUs found:"
    echo "$gpu_list" | while IFS= read -r line; do
        echo -e "\t$line"
    done

    for vendor in "${priority[@]}"; do
        if [[ "$vendor" == "nvidia" ]]; then
            # Check if nvidia-smi works
            if ! command -v nvidia-smi &> /dev/null || ! nvidia-smi &> /dev/null; then
                echo "WARNING: nvidia-smi not available or failed, skipping NVIDIA GPU." >&2
                continue
            fi
        fi

        # Search for the vendor in the GPU list from lspci
        gpu_info=$(echo "$gpu_list" | grep -i "$vendor" | head -n 1)
        if [ -n "$gpu_info" ]; then

            # Special scenario: Microsoft vendor GPUs in WSL
            if [[ "$vendor" == "microsoft" ]]; then
                # Find valid GPU device paths
                files=()
                for file in /dev/dri/card*; do
                    if [ -e "$file" ]; then
                        files+=("$file")
                    fi
                done

                # Check if we found any GPU device paths
                if [ ${#files[@]} -eq 0 ]; then
                    # Docker Desktop only exposes /dev/dxg and hides the vendor, so ask Mesa which GPU it can render with
                    # DRI_NAME stays unset because VirtualGL is not needed there
                    for name in NVIDIA AMD Intel; do
                        if MESA_D3D12_DEFAULT_ADAPTER_NAME="$name" GALLIUM_DRIVER=d3d12 timeout 10 eglinfo -B -p surfaceless 2> /dev/null | grep -q "D3D12 ($name"; then
                            export DRI_VENDOR="${name,,}"
                            export GALLIUM_DRIVER="d3d12"
                            export MESA_D3D12_DEFAULT_ADAPTER_NAME="$name"
                            echo "GPU selected:"
                            echo -e "\tDRI_VENDOR: $DRI_VENDOR (WSL /dev/dxg)"
                            return 0
                        fi
                    done
                    echo "WARNING: 'Microsoft' vendor found, but no GPU in /dev/dri directory." >&2
                    continue
                fi

                # Keep the first GPU device path
                device_path="${files[0]}"
                echo "INFO: GPU candidates found at ${files[*]} (keeping $device_path)." >&2

                # Check if 'nvidia-smi' is available
                if command -v nvidia-smi &> /dev/null || nvidia-smi &> /dev/null; then
                    echo "INFO: 'nvidia-smi' available. Most likely an NVIDIA GPU in WSL." >&2
                else
                    echo "INFO: 'nvidia-smi' not available. Most likely an Intel/AMD GPU in WSL." >&2
                fi
                device=$(basename "$device_path")
            else
                # Get the device ID (card0, card1, etc.)
                bus=$(echo "$gpu_info" | cut -d' ' -f1)
                device=$(ls /sys/bus/pci/devices/$bus/drm | grep card)
    
                # Check if corresponding dri path exists
                device_path="/dev/dri/$device"
                if [ ! -e $device_path ]; then
                    echo "Warning: Skipping $device_path does not exist."
                    continue
                fi
            fi
            if [ -n "$device" ]; then
                # Set the DRI_NAME environment variable to the card name (e.g., card0, card1)
                export DRI_NAME="$device"
                export DRI_VENDOR="$vendor"

                # Echo the selected vendor and DRI_NAME
                echo "GPU selected:"
                echo -e "\t$gpu_info"
                echo -e "\tDRI_VENDOR: $DRI_VENDOR"
                echo -e "\tDRI_NAME: $DRI_NAME"
                return 0
            fi
        fi
    done


    if [ -n "$preferred_vendor" ]; then
        echo "Warning: No GPU found for requested vendor '$preferred_vendor'"
    else
        echo "Warning: No GPU found for valid vendors: '${priority[@]}'"
    fi
    echo "Falling back to CPU-only mode"

    return 1
}

# Remove from the container the NVIDIA cards that can not be used because the NVIDIA driver is not available.
# Gazebo renders the sensors with the first EGL device, and in laptops with hybrid graphics that one can be
# the NVIDIA card even if another GPU is selected, so no camera would work.
hide_unusable_nvidia() {
    if command -v nvidia-smi &> /dev/null && nvidia-smi &> /dev/null; then
        return
    fi

    for node in /dev/dri/card* /dev/dri/renderD*; do
        driver=$(basename "$(readlink "/sys/class/drm/$(basename "$node")/device/driver")")
        if [ ! -e "$node" ] || [ "$driver" != "nvidia" ]; then
            continue
        fi

        # Only with --device the nodes belong to the container (tmpfs), with a volume they are the ones of the host
        if [ "$(findmnt -n -o FSTYPE -T "$node")" == "tmpfs" ] && rm "$node"; then
            echo "INFO: Hiding $node, the NVIDIA driver is not available." >&2
        else
            echo "WARNING: $node can not be used and could not be hidden, the simulation may fail to render." >&2
        fi
    done
}

# Check if a preferred vendor is passed as an argument
preferred_vendor="${1,,}"  # Convert to lowercase

# Get the GPU device path based on priority and set DRI_NAME
echo -e "\n--- GPU acceleration info ---"
hide_unusable_nvidia
get_gpu_device "$preferred_vendor"
echo -e "-----------------------------\n"
