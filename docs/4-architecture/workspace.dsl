workspace "Meeting-room booking in a coworking space" "One-hour meeting room bookings" {
    model {
        member = person "Member" "Reserves a room for a meeting"
        manager = person "Space Manager" "Manages the schedule and closes bookings"
        systemBooking = softwareSystem "Meeting-room booking in a coworking space" "Reserves meeting rooms and tracks payments" {
            web = container "Web App" "Displays slots and booking results" "HTML, JavaScript" "Browser"
            api = container "API" "Checks capacity, availability and transitions" "Python, WSGI"
            db = container "Database" "Stores members, managers, rooms, slots and bookings" "SQLite" "Database"
        }
        provider = softwareSystem "Payment Provider" "Approves or declines a payment" "External"

        member -> web "Books rooms and pays via"
        manager -> web "Manages the schedule via"
        web -> api "Sends booking requests to" "JSON/HTTP"
        api -> db "Reads and writes bookings in" "SQL"
        api -> provider "Requests payment approval from" "HTTPS"
    }
    views {
        systemContext systemBooking "context" {
            include *
            autolayout tb
        }
        container systemBooking "containers" {
            include *
            autolayout tb
        }
        styles {
            element "Person" {
                shape Person
                background #144366
                color #ffffff
            }
            element "Software System" {
                background #126783
                color #ffffff
            }
            element "External" {
                background #535c72
                color #ffffff
            }
            element "Container" {
                background #126783
                color #ffffff
            }
            element "Database" {
                shape Cylinder
            }
            element "Browser" {
                shape WebBrowser
            }
        }
    }
}
