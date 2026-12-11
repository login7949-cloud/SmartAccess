$(document).ready(function () {

    let deviceList = [];

    let loading = false;

    let dataReliable = false;

    let toastTimer;


    // ======================================
    // NOTIFICATION
    // ======================================

    function showToast(message) {

        clearTimeout(toastTimer);

        $("#toast")
            .stop(true, true)
            .text(message)
            .fadeIn(200);

        toastTimer = setTimeout(function () {

            $("#toast").fadeOut(200);

        }, 3000);

    }


    // ======================================
    // RENDER DEVICE TABLE
    // ======================================

    function renderDevices(devices) {

        $("#device-table").empty();

        if (devices.length === 0) {

            $("<tr>")
                .append(
                    $("<td>")
                        .attr("colspan", 6)
                        .addClass("empty-state")
                        .text("No matching devices found.")
                )
                .appendTo("#device-table");

        } else {

            $.each(devices, function (index, device) {

                let row = $("<tr>");

                let deviceName = $("<div>")
                    .addClass("device-name");

                let deviceIcon = $("<div>")
                    .addClass("device-icon")
                    .append(
                        $("<i>")
                            .addClass("fa-solid fa-laptop")
                    );

                deviceName.append(deviceIcon);

                deviceName.append(
                    $("<span>").text(device.device_name)
                );

                $("<td>")
                    .append(deviceName)
                    .appendTo(row);

                $("<td>")
                    .text(device.ip_address)
                    .appendTo(row);

                $("<td>")
                    .text(device.mac_address)
                    .appendTo(row);

                $("<td>")
                    .text(device.role)
                    .appendTo(row);

                let currentStatus = dataReliable
                    ? device.status
                    : "UNVERIFIED";

                let statusClass =
                    currentStatus === "ONLINE"
                        ? "status-online"
                        : "status-other";

                let status = $("<span>")
                    .addClass("status-badge")
                    .addClass(statusClass)
                    .text(currentStatus);

                $("<td>")
                    .append(status)
                    .appendTo(row);

                let manageButton = $("<button>")
                    .addClass("manage-button")
                    .attr("data-id", device.id)
                    .text("Manage");

                $("<td>")
                    .append(manageButton)
                    .appendTo(row);

                $("#device-table").append(row);

            });

        }

        $("#device-count").text(
            "Showing " +
            devices.length +
            " of " +
            deviceList.length +
            " devices"
        );

    }


    // ======================================
    // SEARCH DEVICES
    // ======================================

    function filterDevices() {

        let keyword = $("#device-search")
            .val()
            .toLowerCase()
            .trim();

        let filtered = $.grep(
            deviceList,
            function (device) {

                let information = [

                    device.device_name,
                    device.ip_address,
                    device.mac_address,
                    device.role,
                    device.status

                ].join(" ").toLowerCase();

                return information.includes(keyword);

            }
        );

        renderDevices(filtered);

    }


    // ======================================
    // DEVICE DISTRIBUTION
    // ======================================

    function updateDistribution(data) {

        let total = data.total_devices;

        let online = data.online_devices;

        let other = data.other_devices;

        let onlinePercentage =
            total > 0 ? (online / total) * 100 : 0;

        let otherPercentage =
            total > 0 ? (other / total) * 100 : 0;

        $("#online-count").text(online);

        $("#other-count").text(other);

        $("#online-bar").css(
            "width",
            onlinePercentage + "%"
        );

        $("#other-bar").css(
            "width",
            otherPercentage + "%"
        );

    }


    // ======================================
    // LOAD DASHBOARD DATA
    // ======================================

    function loadDashboard(manualRefresh = false) {

        if (loading) {

            return;

        }

        loading = true;

        $("#refresh-btn").prop("disabled", true);

        $.ajax({

            url: "/api/dashboard",

            method: "GET",

            dataType: "json",

            timeout: 10000,

            success: function (data) {

                dataReliable =
                    data.hotspot_active &&
                    !data.scan_error &&
                    Boolean(data.last_scan);

                $("#hotspot-ip").text(
                    data.hotspot_ip
                );

                $("#hotspot-status").text(
                    data.hotspot_active
                        ? "Gateway Detected"
                        : "Gateway Not Detected"
                );

                $("#total-devices").text(
                    data.total_devices
                );

                $("#online-devices").text(
                    dataReliable
                        ? data.online_devices
                        : "--"
                );

                $("#blocked-requests").text(
                    data.blocked_requests
                );

                $("#security-alerts").text(
                    data.security_alerts
                );

                $("#category-count").text(
                    data.categories + " categories"
                );

                deviceList = data.devices;

                filterDevices();

                updateDistribution(data);

                if (data.scan_error) {

                    $("#last-update").text(
                        "Scanner error: " +
                        data.scan_error
                    );

                    $("#live-badge").addClass("error");

                } else {

                    $("#last-update").text(
                        "Last scan: " +
                        (data.last_scan || "Waiting...")
                    );

                    $("#live-badge").removeClass("error");

                }

                if (manualRefresh) {

                    showToast("Dashboard data refreshed.");

                }

            },

            error: function () {

                dataReliable = false;

                $("#online-devices").text("--");

                $("#hotspot-status").text("Unknown");

                $("#live-badge").addClass("error");

                $("#last-update").text(
                    "Unable to connect to the server."
                );

                filterDevices();

                if (manualRefresh) {

                    showToast("Failed to refresh dashboard.");

                }

            },

            complete: function () {

                loading = false;

                $("#refresh-btn").prop("disabled", false);

            }

        });

    }


    // ======================================
    // JQUERY EVENTS
    // ======================================

    $("#refresh-btn").on("click", function () {

        loadDashboard(true);

    });


    $("#device-search").on("input", function () {

        filterDevices();

    });


    $("#menu-toggle").on("click", function () {

        $("body").toggleClass("sidebar-hidden");

    });


    $(".future-menu").on("click", function () {

        let menuName = $(this).text().trim();

        showToast(
            menuName +
            " is currently under development."
        );

    });


  // ======================================
// DEVICE MANAGEMENT
// ======================================

function openDeviceModal(deviceId) {

    $.ajax({

        url: "/api/devices/" + deviceId,

        method: "GET",

        success: function (device) {

            $("#device-id").val(device.id);

            $("#device-name").val(device.device_name);

            $("#device-ip").val(device.ip_address);

            $("#device-mac").val(device.mac_address);

            $("#device-status").val(device.status);

            $("#device-role").html(
                '<option value="">Unassigned</option>'
            );

            $.ajax({

                url: "/api/roles",

                method: "GET",

                success: function (roles) {

                    $.each(roles, function (index, role) {

                        let option = $("<option>")
                            .val(role.id)
                            .text(role.name);

                        $("#device-role").append(option);

                    });

                    $("#device-role").val(
                        device.role_id == null
                            ? ""
                            : String(device.role_id)
                    );

                    $("#device-modal").css(
                        "display",
                        "flex"
                    );

                },

                error: function () {

                    showToast("Failed to load user roles.");

                }

            });

        },

        error: function () {

            showToast("Failed to load device information.");

        }

    });

}


// OPEN MODAL

$(document).on(
    "click",
    ".manage-button",
    function () {

        let deviceId = $(this).attr("data-id");

        openDeviceModal(deviceId);

    }
);


// CLOSE MODAL

function closeDeviceModal() {

    $("#device-modal").fadeOut(150);

}

$("#close-modal, #cancel-modal").on(
    "click",
    closeDeviceModal
);


// CLOSE WHEN CLICKING OUTSIDE

$("#device-modal").on("click", function (event) {

    if (event.target === this) {

        closeDeviceModal();

    }

});


// SAVE DEVICE

$("#device-form").on("submit", function (event) {

    event.preventDefault();

    let deviceId = $("#device-id").val();

    let deviceName = $("#device-name").val().trim();

    let roleValue = $("#device-role").val();

    if (!deviceName) {

        showToast("Device name cannot be empty.");

        return;

    }

    let payload = {

        device_name: deviceName,

        role_id: roleValue === ""
            ? null
            : Number(roleValue)

    };

    $(".save-button").prop("disabled", true);

    $.ajax({

        url: "/api/devices/" + deviceId,

        method: "PUT",

        contentType: "application/json",

        data: JSON.stringify(payload),

        success: function (response) {

            closeDeviceModal();

            showToast(response.message);

            loadDashboard();

        },

        error: function (xhr) {

            let message = "Failed to update device.";

            if (xhr.responseJSON) {

                message = xhr.responseJSON.message;

            }

            showToast(message);

        },

        complete: function () {

            $(".save-button").prop("disabled", false);

        }

    });

});

    // ======================================
    // INITIALIZATION
    // ======================================

    loadDashboard();

    setInterval(function () {

        loadDashboard();

    }, 5000);

});