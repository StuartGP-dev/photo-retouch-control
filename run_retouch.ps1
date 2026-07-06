param(
    [string]$Listing = "bijoux/O18",
    [string]$Config = "config.example.yaml",
    [string]$Profile = "gentle"
)

python -m common.photo_retouch_control.apply_filters --listing $Listing --config $Config --profile $Profile
